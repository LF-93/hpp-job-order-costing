# Perhitungan HPP Job Order untuk Pabrik Converter Roll (Python)

Mesin hitung HPP bulanan untuk pabrik yang mencetak (flexo) dan memotong (slitting) jumbo roll menjadi thermal roll dan label. Data mutasi barang dari ERP diolah menjadi nilai persediaan per SKU, biaya per memo (job order), WIP, dan laporan HPP periodik yang harus seimbang (KONTROL = 0) setiap bulan.

> **Semua data di repository ini fiktif.** Kode ini adalah penulisan ulang yang rapi dan umum dari sistem HPP yang saya bangun dan jalankan di tempat kerja. Item, harga, supplier, akun dan jumlah di `data/sample` milik perusahaan karangan ("PT Contoh Label").

## Masalah

ERP perusahaan hanya mencatat barang masuk dan keluar, tanpa modul costing. HPP harus disusun setiap bulan dari puluhan ribu baris mutasi:

- bahan baku dinilai dalam tiga satuan sekaligus (roll, kg, m²);
- jumbo dikirim ke subcon untuk dipotong dan kembali dalam ukuran lain;
- satu memo melewati dua tahap produksi (cetak lalu slitting), kadang berbulan-bulan;
- BOP dari Trial Balance harus dibagi ke hasil produksi;
- sisa bahan memo yang sudah selesai tertinggal di WIP.

## Yang dikerjakan

| Tahap | Aturan |
| --- | --- |
| Master item | Merapikan Type dan REMARK; menentukan item dinilai per unit atau per kg; menghitung luas per roll. |
| Kartu stock | Mengelompokkan setiap mutasi menurut awalan nomor form (BPB, BPBB, BRBB, BSTHP, BPHP, BSTBJ, SJ-MO, MH, SJ, ADJ). |
| Pembelian | Valuta asing dikonversi dengan **kurs pajak mingguan**, ditambah ongkos angkut dan biaya impor. |
| Harga rata-rata | Rata-rata tertimbang bulanan per item, dihitung ulang setelah barang kembali dari subcon. |
| Subcon (MO/MH) | Nilai bahan yang dikirim diakumulasi per PO; hasil yang kembali mendapat nilai **sebanding luas**, ditambah tarif potong per kg atau tarif jasa per roll. Sisa nilai dibereskan saat PO ditutup. |
| Job order per memo | Bahan dikumpulkan per memo sejak dibuka, melalui tahap cetak (jumbo cetak) dan slitting. BSTBJ dinilai dengan **sisa** biaya per roll memo, sehingga BSTBJ bulan lalu tidak dinilai ulang. |
| Penutupan WIP | Memo yang semua SPK-nya close dan sisanya < 2% ditutup otomatis: masuk BSTBJ bulan ini atau langsung ke HPP. Sisa yang lebih besar masuk daftar review. |
| BOP & BPOP | BOP Trial Balance dikurangi biaya subcon yang sudah dibebankan dengan tarif, dibagi per kg hasil. BPOP divisi cetak hanya dibebankan ke produk cetak. |
| Laporan & kontrol | Laporan periodik (pemakaian bahan → barang tersedia → HPP) dibandingkan dengan nilai per item. **KONTROL = saldo akhir menurut arus − saldo akhir per item, harus 0.** |
| Pengecekan | Form tak dikenal, SKU tidak ada di master, form produksi tanpa SPK, stok minus, stok tanpa harga, selisih qty BPB, BSTHP vs BPHP, memo yang tertahan di WIP. |

## Hasil di tempat kerja (data asli tidak disertakan)

| | Sebelum (Excel manual, perkiraan) | Sesudah (mesin ini) |
| --- | --- | --- |
| Closing HPP per bulan | ±59 jam (±7,4 hari kerja) | ±5 jam, termasuk ±7 menit komputer menghitung |
| Hitung ulang bulan lama | berhari-hari | ±1 jam, bisa ditinggal |
| KONTROL | dicek manual | **0 selama 10 bulan berturut-turut** |
| Selisih pemakaian bahan vs BBK | ditambal penyesuaian manual | sekitar **±0,1%** dari pemakaian bahan setiap bulan setelah bulan pertama (bulan pertama menampung pembersihan sisa tahun-tahun sebelumnya) |

## Cara menjalankan

```bash
pip install -r requirements.txt
python scripts/make_sample_data.py
python -m hpp --data data/sample --months 2026-01 2026-02 2026-03 --out output
python -m pytest -q
```

Setiap bulan menghasilkan `output/hpp_report_<bulan>.xlsx`. Keadaan akhir bulan (stok, PO subcon, memo) disimpan di `output/state/<bulan>/` dan menjadi saldo awal bulan berikutnya.

Penulis: Lensy Fajarwati — cost accountant 12 tahun (HPP, varians BOM, analisis margin, otomasi data ERP dengan Python).
