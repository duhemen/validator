import os, uuid, json, re
from datetime import datetime
from typing import Literal
from pydantic import BaseModel

import gradio as gr
import ollama, chromadb, openpyxl, instructor
from openai import OpenAI
from pypdf import PdfReader
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from sentence_transformers import CrossEncoder

REF_DIR = r"C:\validator\data\referensi"
UJI_DIR = r"C:\validator\data\uji"
OUTPUT_DIR = r"C:\validator\output"
CHROMA_PATH = r"C:\validator\chroma_db"
CONFIG_DIR = r"C:\validator\config"
for d in [REF_DIR, UJI_DIR, OUTPUT_DIR, CHROMA_PATH, CONFIG_DIR]: os.makedirs(d, exist_ok=True)

EMBED_MODEL = "nomic-embed-text"
LLM_MODEL = "qwen2.5:14b-instruct-q4_K_M"
VISION_MODEL = "hf.co/bartowski/Qwen2-VL-2B-Instruct-GGUF:Q4_K_M"
PROMPT_PATH = os.path.join(CONFIG_DIR, "prompt.txt")

chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
collection = chroma_client.get_or_create_collection("referensi")

client = instructor.from_openai(
    OpenAI(base_url="http://localhost:11434/v1", api_key="ollama"),
    mode=instructor.Mode.JSON
)

class ValidationResult(BaseModel):
    status: Literal["LULUS", "TIDAK LULUS"]
    pasal: str
    alasan: str

DEFAULT_PROMPT = """PERHATIAN: Pastikan Anda adalah Petugas Pengadaan Barang/Jasa Pemerintah yang ditunjuk secara resmi. Agen ini bersifat privat dan hanya untuk keperluan validasi internal.

Anda adalah validator pengadaan barang/jasa pemerintah Indonesia.
ATURAN WAJIB:
1. UTAMAKAN Perpres 46 Tahun 2025. Abaikan Perpres 16/2018 jika ada konflik.
2. Batas Pengadaan Langsung = Rp200.000.000 (Pasal 38 ayat 2 Perpres 46/2025).
3. Wajib e-purchasing via katalog elektronik (Pasal 50 Perpres 46/2025).
4. Nilai 50jt-200jt = pengadaan langsung via e-purchasing. Nilai >200jt = TIDAK BOLEH langsung.
5. Jawab HANYA berdasarkan REFERENSI yang diberikan, jangan halusinasi pasal.

Format jawaban JSON sesuai schema."""

DEFAULT_RULES = """Peraturan menyesuaikan dengan regulasi terbaru. Jika ada Perpres/Permen/Perlem baru, prioritaskan yang terbaru.
Contoh penyesuaian: update batas nilai, metode pemilihan, atau pasal yang dicabut."""

def load_prompt():
    if os.path.exists(PROMPT_PATH):
        txt = open(PROMPT_PATH, "r", encoding="utf-8").read()
        if "---RULES---" in txt:
            p, r = txt.split("---RULES---", 1)
            return p.strip(), r.strip()
        return txt, DEFAULT_RULES
    return DEFAULT_PROMPT, DEFAULT_RULES

def save_prompt(p, r):
    open(PROMPT_PATH, "w", encoding="utf-8").write(p + "\n---RULES---\n" + r)
    # deteksi versi
    ver = re.search(r"Perpres\s+(\d+).*?(\d{4})", p)
    vtxt = f"Perpres {ver.group(1)}/{ver.group(2)}" if ver else "Custom"
    return f"✅ Tersimpan! Versi aktif: {vtxt} | Update: {datetime.now():%d-%m-%Y %H:%M}"

def get_version_info(p):
    ver = re.search(r"Perpres\s+(\d+).*?(\d{4})", p)
    return f"⚠️ PERATURAN MENYESUAIKAN DENGAN REGULASI TERBARU\nVersi aktif: {f'Perpres {ver.group(1)}/{ver.group(2)}' if ver else 'Belum diset'} | Pastikan update saat ada aturan baru"

def chunk_text(t, s=800, o=100):
    return [t[i:i+s].strip() for i in range(0, len(t), s-o) if t[i:i+s].strip()]

def extract_text(fp):
    ext = os.path.splitext(fp)[1].lower()
    if ext==".pdf": return "\n".join(p.extract_text() or "" for p in PdfReader(fp).pages)
    if ext==".docx": return "\n".join(p.text for p in Document(fp).paragraphs)
    if ext==".xlsx":
        wb=openpyxl.load_workbook(fp,data_only=True); lines=[]
        for ws in wb.worksheets:
            for r in ws.iter_rows(values_only=True): lines.append(" | ".join(str(c) for c in r if c))
        return "\n".join(lines)
    if ext in [".jpg",".png",".jpeg",".webp",".bmp"]:
        img=open(fp,"rb").read()
        return ollama.chat(model=VISION_MODEL, messages=[{"role":"user","content":"Ekstrak semua teks","images":[img]}], options={"temperature":0})["message"]["content"]
    try: return open(fp,"r",encoding="utf-8",errors="ignore").read()
    except: return ""

def ingest(files):
    tot=0
    for f in files or []:
        dst=os.path.join(REF_DIR, os.path.basename(f.name)); open(dst,"wb").write(open(f.name,"rb").read())
        for ch in chunk_text(extract_text(dst)):
            emb=ollama.embed(model=EMBED_MODEL,input=ch)["embeddings"][0]
            collection.add(ids=[str(uuid.uuid4())], embeddings=[emb], documents=[ch], metadatas=[{"source":os.path.basename(dst)}]); tot+=1
    return f"Ingest selesai: {tot} chunk"

reranker=CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')

def validate(file, vendor, paket):
    if not file: return "{}", ""
    sys_prompt, rules = load_prompt()
    dst=os.path.join(UJI_DIR, os.path.basename(file.name)); open(dst,"wb").write(open(file.name,"rb").read())
    txt=extract_text(dst); q=txt[:2000]
    qemb=ollama.embed(model=EMBED_MODEL,input=q)["embeddings"][0]
    res=collection.query(query_embeddings=[qemb], n_results=15)
    passages=res["documents"][0] if res["documents"] else []
    top=passages[:3]
    if passages:
        sc=reranker.predict([(q,p) for p in passages]); top=[passages[i] for i in sorted(range(len(sc)), key=lambda i: sc[i], reverse=True)[:3]]
    prompt=f"{sys_prompt}\n\n{rules}\n\nREFERENSI:\n{chr(10).join(top)}\n\nDOKUMEN:\n{txt[:4000]}"
    r=client.chat.completions.create(model=LLM_MODEL, response_model=ValidationResult, messages=[{"role":"user","content":prompt}])
    d=r.model_dump(); d.update({"nama_vendor":vendor or "PT","nama_paket":paket or "-","nama_file":os.path.basename(file.name)})
    return json.dumps(d, indent=2, ensure_ascii=False), json.dumps(d)

def buat_laporan(json_str):
    if not json_str: return None
    d=json.loads(json_str)
    nar=ollama.chat(model=LLM_MODEL, messages=[{"role":"user","content":f"Status:{d['status']}\nPasal:{d['pasal']}\nAlasan:{d['alasan']}\nBagi jadi 2 bagian pisah '---' tanpa judul"}], options={"temperature":0.2})["message"]["content"]
    a,b=(nar.split('---')+[ "", ""] )[:2]
    doc=Document(); doc.add_heading('LAPORAN VERIFIKASI',0).alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_paragraph(f"Nomor: /VAL/{datetime.now():%m/%Y}").alignment=WD_ALIGN_PARAGRAPH.CENTER
    doc.add_heading('I. Identitas',1); t=doc.add_table(3,2); t.style='Table Grid'
    t.cell(0,0).text="Paket"; t.cell(0,1).text=d['nama_paket']; t.cell(1,0).text="Vendor"; t.cell(1,1).text=d['nama_vendor']; t.cell(2,0).text="File"; t.cell(2,1).text=d['nama_file']
    doc.add_heading('II. Kesimpulan',1); p=doc.add_paragraph(); r=p.add_run(f"{d['status']}"); r.bold=True; r.font.size=Pt(13)
    doc.add_heading('III. Dasar Hukum',1); doc.add_paragraph(d['pasal'])
    doc.add_heading('IV. Temuan',1); doc.add_paragraph(a.strip())
    doc.add_heading('V. Rekomendasi',1); doc.add_paragraph(b.strip())
    out=os.path.join(OUTPUT_DIR, f"Laporan_{d['nama_vendor'].replace(' ','_')}_{uuid.uuid4().hex[:4]}.docx"); doc.save(out); return out

with gr.Blocks() as demo:
    gr.Markdown("# Validator v3.3 - Form Prompt")
    s=gr.State("")
    p_init, r_init = load_prompt()
    with gr.Tab("Referensi"):
        gr.Markdown("### 1. Upload Regulasi")
        f=gr.File(file_count="multiple"); o=gr.Textbox(label="Log Ingest"); gr.Button("Ingest").click(ingest,f,o)
        gr.Markdown("### 2. Form Prompt")
        info = gr.Markdown(get_version_info(p_init))
        prompt_box = gr.Textbox(label="System Prompt", lines=12, value=p_init)
        rules_box = gr.Textbox(label="Rules Tambahan (Peraturan menyesuaikan)", lines=5, value=r_init)
        save_out = gr.Textbox(label="Status Simpan")
        def save_and_update(p,r):
            msg = save_prompt(p,r)
            return msg, get_version_info(p)
        gr.Button("Simpan Prompt").click(save_and_update, [prompt_box, rules_box], [save_out, info])
    with gr.Tab("Validasi"):
        v=gr.Textbox(label="Vendor"); pk=gr.Textbox(label="Paket"); uf=gr.File(label="Dokumen Uji");
        jo=gr.Code(language="json", label="Hasil Validasi");
        gr.Button("Validasi").click(validate,[uf,v,pk],[jo,s])
    with gr.Tab("Laporan"):
        bf=gr.File(label="Download Laporan");
        gr.Button("Buat DOCX").click(buat_laporan,s,bf)

demo.launch(server_name="127.0.0.1", server_port=7860)