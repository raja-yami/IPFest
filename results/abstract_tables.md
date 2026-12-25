# Tabel siap kutip untuk abstrak

Dihasilkan oleh `scripts/export_abstract_tables.py`. Jangan edit manual.

## 1. Ringkasan filter 5 sumur Volve

| Langkah | Baris | Dibuang |
| --- | --- | --- |
| Data mentah (sheet Daily Production Data) | 15.634 | - |
| FLOW_KIND = production | 9.161 | -6.473 |
| ON_STREAM_HRS >= 20 | 7.459 | -1.702 |
| Keluarkan sumur F-5 | 7.339 | -120 |
| Buang baris NaN pada kolom wajib | 7.336 | -3 |
| Buang choke/dP/WHP/minyak <= 0 (**dataset utama**) | 7.334 | -2 |

Dataset utama: **7.334 baris**, 5 sumur, 2008-02-13 s.d. 2016-09-16. Dibuang karena NaN: 3 baris (F-11, DP/WHP/WHT kosong). Dibuang karena nilai <= 0: 2 baris (AVG_WHP_P = 0).

| Sumur | Hari bersih | Periode | Median q_oil (Sm3/hari) |
| --- | --- | --- | --- |
| 15/9-F-12 | 2.634 | 2008-02-13 s.d. 2016-08-12 | 830,9 |
| 15/9-F-14 | 2.529 | 2008-07-13 s.d. 2016-07-12 | 1.061,3 |
| 15/9-F-11 | 1.054 | 2013-07-25 s.d. 2016-09-16 | 1.109,3 |
| 15/9-F-15 D | 717 | 2014-01-16 s.d. 2016-07-05 | 193,0 |
| 15/9-F-1 C | 400 | 2014-04-22 s.d. 2016-04-06 | 356,6 |

**Rekonsiliasi 7.334 -> 7.249 (hanya penjelasan selisih, bukan dataset kedua):**

| Komponen | Baris |
| --- | --- |
| Dataset utama | 7.334 |
| Baris dengan 0 < DP_CHOKE_SIZE < 0,5 bar | -83 |
| Baris dengan BORE_WAT_VOL < 0 | -2 |
| Baris yang berada di kedua kelompok | +0 |
| Hasil | 7.249 |

Definisi utama abstrak: **7.334 baris**. Angka 7.249 hanya muncul bila dua kelompok di atas dibuang; angka itu tidak dipakai di abstrak. Simulasi WAPE berjalan pada 7.334 baris; baris dP < 0,5 bar dan BORE_WAT_VOL < 0 tetap dipertahankan (BORE_WAT_VOL negatif di-clip ke 0 pada q_wat saja).

## 2. WAPE laju minyak antar-uji (%)

| Jarak antar uji | Cara Biasa | Aturan Sederhana | GP Minimal | Jumlah uji | Hari-sumur dievaluasi |
| --- | --- | --- | --- | --- | --- |
| 6 hari | 9,50 | 7,94 | 8,86 | 490 | 6.839 |
| 12 hari | 13,17 | 10,49 | 12,50 | 250 | 7.079 |
| 20 hari | 15,43 | 12,68 | 14,50 | 152 | 7.177 |
| 30 hari | 19,62 | 16,09 | 17,27 | 102 | 7.227 |

Lebih rendah lebih baik. Ketiga metode memakai kalender uji, jumlah uji, dan hari evaluasi yang sama (dicek lewat `assert` di skrip).

**Perbaikan relatif GP Minimal (positif = lebih baik):**

| Jarak antar uji | GP vs Cara Biasa (%) | GP vs Aturan Sederhana (%) |
| --- | --- | --- |
| 6 hari | 6,76 | -11,49 |
| 12 hari | 5,10 | -19,15 |
| 20 hari | 6,07 | -14,30 |
| 30 hari | 11,94 | -7,39 |

**Catatan diagnostik `GP_sigma_only`** (kode: mode `gp_selection_only`). Laju prediksi memakai fisika (q_fis) tanpa koreksi GP. GP hanya mengisi skor risiko R = jumlah(sigma x q) untuk memilih sumur. Bukan metode utama.

| Jarak antar uji | GP_sigma_only | Aturan Sederhana | GP Minimal |
| --- | --- | --- | --- |
| 6 hari | 7,81 | 7,94 | 8,86 |
| 12 hari | 10,32 | 10,49 | 12,50 |
| 20 hari | 13,33 | 12,68 | 14,50 |
| 30 hari | 16,01 | 16,09 | 17,27 |

Pembanding silang dengan `results/wape_comparison.csv`: cocok.

## 3. Sanity check contoh F-14 (2010-05-27 -> 2010-06-28)

| Besaran | Nilai |
| --- | --- |
| Laju uji (2010-05-27) | 2.755,10 Sm3/hari |
| Choke / dP saat uji | 71,18 % / 13,18 bar |
| Choke / dP saat prediksi (2010-06-28) | 59,60 % / 17,53 bar |
| Laju fisika q_fis | 2.660,57 Sm3/hari |
| Laju sebenarnya | 2.380,72 Sm3/hari |
| Error fisika | 11,75 % |
| Error laju uji dianggap tetap | 15,73 % |

Rumus: q_fis = q_uji x (choke / choke_uji) x sqrt(dP / dP_uji).

## 4. Eksperimen GP_liquid_choke (laju cairan x water cut terakhir)

Satu eksperimen (`scripts/run_gp_liquid_choke.py`) pada 7.334 baris, jadwal dan jumlah uji sama. q_oil_hat = q_liq_hat x (1 - WC_uji_terakhir). q_liq_hat = fisika choke/dP pada laju cairan x exp(residual GP). Semua masukan hanya dari uji dengan tanggal < d.

| Jarak antar uji | Cara Biasa | Aturan Sederhana | GP_sigma_only | GP_liquid_choke | sigma_only vs Aturan (%) | liquid_choke vs Aturan (%) |
| --- | --- | --- | --- | --- | --- | --- |
| 6 hari | 9,50 | 7,94 | 7,81 | 8,44 | 1,73 | -6,25 |
| 12 hari | 13,17 | 10,49 | 10,32 | 13,48 | 1,64 | -28,54 |
| 20 hari | 15,43 | 12,68 | 13,33 | 14,50 | -5,06 | -14,32 |
| 30 hari | 19,62 | 16,09 | 16,01 | 16,80 | 0,47 | -4,47 |

Selisih = (WAPE Aturan - WAPE varian) / WAPE Aturan x 100; positif berarti lebih baik. Kriteria >= 10% pada minimal 3 dari 4 jarak: GP_liquid_choke lolos 0/4, status **GAGAL**.

## 5. Status klaim dari rencana kerja lama

| Klaim | Status terhadap kode saat ini |
| --- | --- |
| Label "Dengan ML" pada tabel rencana | Usang. Teks rencana menyebut ML hanya memilih sumur, jadi kolom itu padanan `GP_sigma_only` (`gp_selection_only`), bukan `GP Minimal`. Selisih angka dokumen vs kode 0,01 s.d. 0,61 poin. |
| Klaim "ML menurunkan error 10 sampai 24%" | Berlaku untuk angka lama dokumen (9,9 s.d. 24,1% vs Cara Biasa). Kode saat ini: `GP_sigma_only` 13,7 s.d. 21,7%, `GP Minimal` 5,1 s.d. 11,9%. Jangan dikutip tanpa menyebut varian. Penurunan itu hampir semuanya dari fisika (Aturan Sederhana). |
| Target ">=10% di 3 dari 4 jarak" (ML vs Aturan Sederhana) | Tidak tercapai: `GP_sigma_only` 0/4, `GP Minimal` 0/4 jarak. Rentang vs Aturan Sederhana: `GP_sigma_only` -5,1 s.d. 1,7%, `GP Minimal` -19,1 s.d. -7,4%. |
| Catatan "F-5 hanya 160 hari" | Benar untuk baris `FLOW_KIND = production` (160 baris). Setelah `ON_STREAM_HRS >= 20` tersisa 120 baris; itu yang dibuang kode (120 baris). |
| Klaim "hasilnya 7.249 hari data dari lima sumur" | Usang. Setelah jam alir >= 20 dan F-5 keluar, kode menghasilkan 7.339 baris, dan 7.334 baris setelah NaN dan nilai <= 0. 7.249 adalah rekonsiliasi (bagian 1), bukan dataset. |

**Angka tabel rencana lama vs kode (dokumen / kode; kolom ML: dokumen / GP_sigma_only / GP Minimal):**

| Jarak antar uji | Cara Biasa | Aturan Sederhana | ML |
| --- | --- | --- | --- |
| 6 hari | 9,2 / 9,50 | 7,9 / 7,94 | 7,8 / 7,81 / 8,86 |
| 12 hari | 12,7 / 13,17 | 10,4 / 10,49 | 9,8 / 10,32 / 12,50 |
| 20 hari | 14,2 / 15,43 | 12,5 / 12,68 | 12,8 / 13,33 / 14,50 |
| 30 hari | 20,3 / 19,62 | 15,8 / 16,09 | 15,4 / 16,01 / 17,27 |
