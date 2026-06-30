# Validator AI Pengadaan Lokal

![Perpres 46/2025](https://img.shields.io/badge/Perpres-46%2F2025-blue) ![Offline](https://img.shields.io/badge/Mode-100%25%20Offline-green) ![Tested](https://img.shields.io/badge/Tested-30%20Jun%202026-orange)

Agen AI lokal untuk validasi dokumen pengadaan barang/jasa pemerintah Indonesia. 100% offline, data tidak keluar dari laptop.

> **Tested:** LULUS uji batas Rp200jt (Perpres 46/2025 Pasal 38 ayat 2)

## ✨ Fitur Utama

- **Form Prompt** - edit aturan tanpa coding
- **Peraturan menyesuaikan** - header otomatis update saat ada Perpres baru
- **RAG ChromaDB** - jawaban berdasarkan dokumen asli, bukan halusinasi
- **Laporan DOCX** - siap tanda tangan

## 🚀 Cara Install (5 menit)

### 1. Clone & Install
```bash
git clone https://github.com/emenplk/validator-pengadaan.git
cd validator-pengadaan
pip install -r requirements.txt

2. Download Model Ollama
Bash
ollama pull nomic-embed-text
ollama pull qwen2.5:14b-instruct-q4_K_M
ollama pull hf.co/bartowski/Qwen2-VL-2B-Instruct-GGUF:Q4_K_M
3. Jalankan
Bash
python app.py
Buka http://127.0.0.1:7860

📖 User Guide
A. Setup Pertama (Sekali saja)
Tab Referensi → Upload file:
Perpres_46_2025.pdf
PerLKPP_2_2025.pdf
SE_Kepala_LKPP_1_2025.pdf
Klik Ingest (tunggu 2-3 menit)
Di Form Prompt, klik Simpan Prompt
Pastikan muncul: "Versi aktif: Perpres 46/2025"
B. Cara Validasi Dokumen
Langkah 1 - Tab Validasi

Vendor: PT MajuJaya
Paket: Pengadaan ATK 2025
Dokumen Uji: upload Surat Penawaran.docx
Klik Validasi
Langkah 2 - Baca Hasil

{
  "status": "LULUS",
  "pasal": "Pasal 50 Perpres 46/2025 dan Pasal 38 ayat 2",
  "alasan": "Penawaran Rp195.000.000 sesuai batas..."
}

Langkah 3 - Buat Laporan

Tab Laporan → Klik Buat DOCX
File tersimpan di output/
C. Contoh Kasus Nyata
Nilai

Hasil

Alasan

Rp195.000.000

LULUS

Di bawah Rp200jt (Pasal 38 ayat 2)

Rp250.000.000

TIDAK LULUS

Melebihi batas pengadaan langsung

D. Update Peraturan Baru (2026 dst)
Upload Perpres baru ke Tab Referensi → Ingest
Edit System Prompt:
Code
UTAMAKAN Perpres XX Tahun 2026
Batas Pengadaan Langsung = RpXXX
Klik Simpan Prompt
Header otomatis berubah: "Versi aktif: Perpres XX/2026"
E. Troubleshooting
Masih muncul Pasal 54?
→ Belum ingest Perpres 46/2025. Hapus chroma_db, ingest ulang.

Lambat?
→ Ganti model: qwen2.5:7b-instruct di app.py baris 18

Error instructor?
→ pip install instructor>=1.15.0

⚠️ Etika Penggunaan
PERHATIAN: Pastikan Anda adalah Petugas Pengadaan yang ditunjuk resmi. Agen ini bersifat privat dan hanya alat bantu validasi internal, bukan pengganti keputusan Pejabat Pembuat Komitmen.

📁 Struktur Folder
Code
C:\validator\
├── data\referensi\   # taruh PDF Perpres di sini (di-ignore git)
├── data\uji\         # dokumen vendor (di-ignore)
├── output\           # laporan DOCX (di-ignore)
├── chroma_db\        # database vektor (di-ignore)
└── config\prompt.txt # setting prompt (di-ignore)

📄 Lisensi