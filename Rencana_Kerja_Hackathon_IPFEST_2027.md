# Rencana kerja Hackathon IPFEST 2027

22 Desember 2026 · Amsya

Abstrak dikumpulkan paling lambat 5 Januari 2027 pukul 23:59 WIB, dengan target internal sehari lebih awal.

## Kesimpulan

Ide ini layak dikerjakan berdua sampai 5 Januari dan bisa dipakai di dunia kerja. Satu syarat menentukan: ML harus terbukti lebih baik daripada aturan sederhana, dan sampai sekarang belum.

- **Judul kerja:** Which Well to Test Next? Uncertainty-Guided Virtual Flow Metering for Fields with Limited Well Tests (Chamber 1).
- **Bisa dikerjakan?** Ya. Data utamanya publik, dan uji cepatnya selesai dalam hitungan menit di komputer tanpa GPU.
- **Bisa diterapkan?** Ya, dengan penyesuaian. Bagian fisikanya harus diganti model pompa untuk sumur ESP atau sucker rod pump.
- **Mudah di final?** Sedang. Pengerjaannya di rumah selama 4 sampai 5 minggu, tetapi kasus dan datasetnya diberikan panitia, jadi belum tentu soal uji sumur.
- **Hari ini:** pastikan tim sudah terdaftar dan membayar. Pendaftaran terakhir ditutup 11 Desember.

## Cara kerja konsep

Masalahnya adalah alat ukur yang terbatas. Lapangan punya banyak sumur, tetapi separator ujinya biasanya dipakai bergantian.

**Satu separator uji hanya bisa mengukur satu sumur pada satu waktu**

```mermaid
flowchart LR
    S1["Sumur 1"] --> M(["Manifold"])
    S2["Sumur 2"] --> M
    S4["Sumur 4"] --> M
    S3["Sumur 3<br/>sedang diuji"] ==> U["Separator uji<br/>laju sumur 3 terukur langsung"]
    M --> G["Separator produksi<br/>hanya total gabungan sumur lain"]
```

Laju sumur 1, 2, dan 4 harus diperkirakan sampai giliran ujinya tiba.

Konsep ini menjawab dua pertanyaan: berapa laju sumur yang sedang tidak diuji, dan sumur mana yang harus diuji berikutnya. Alurnya lima langkah, diulang tiap hari.

### Langkah 1: perkirakan laju dengan fisika

Laju sejak uji terakhir disesuaikan dengan perubahan bukaan choke dan beda tekanannya.

$$
\hat{q}_{fis} = q_{uji} \times \frac{C_t}{C_{uji}} \times \sqrt{\frac{\Delta P_t}{\Delta P_{uji}}}
$$

- **q̂ fis:** perkiraan laju minyak hari ini, Sm³/hari
- **q uji:** laju minyak saat uji terakhir, Sm³/hari
- **C:** bukaan choke hari ini (t) dan saat uji, %
- **ΔP:** beda tekanan melewati choke hari ini (t) dan saat uji, bar

**Contoh dari data asli.** Sumur F-14 dianggap diuji pada 27 Mei 2010, lalu lajunya diperkirakan untuk 28 Juni 2010. Dari data uji: laju 2.755,10 Sm³/hari, choke 71,18%, dan ΔP 13,18 bar. Dari data 28 Juni: choke 59,60% dan ΔP 17,53 bar.

$$
\hat{q}_{fis} = 2755{,}10 \times \frac{59{,}60}{71{,}18} \times \sqrt{\frac{17{,}53}{13{,}18}}
$$

$$
\hat{q}_{fis} = 2755{,}10 \times 0{,}8373 \times \sqrt{1{,}3300}
$$

$$
\hat{q}_{fis} = 2755{,}10 \times 0{,}8373 \times 1{,}1533
$$

$$
\hat{q}_{fis} = 2660{,}5 \ \text{Sm}^3/\text{hari}
$$

Laju sebenarnya 2.380,72 Sm³/hari. Error fisika 11,8%, lebih kecil daripada 15,7% kalau laju uji lama dianggap tetap. Sisa error itulah tugas ML.

### Langkah 2: ML mengoreksi sisanya

$$
\hat{q} = \hat{q}_{fis} \times e^{r}
$$

- **q̂:** perkiraan akhir laju minyak, Sm³/hari
- **r:** koreksi yang dipelajari ML dari uji sebelumnya, tanpa satuan. Pada contoh di atas nilai idealnya membuat faktor koreksi 0,895

Model awalnya Gaussian Process, karena sekaligus memberi ukuran keraguan (σ) untuk setiap perkiraan.

### Langkah 3: hitung skor risiko tiap sumur

$$
R = \sum_{\text{sejak uji terakhir}} \sigma \times \hat{q}
$$

- **R:** skor risiko, yaitu perkiraan volume yang meragukan sejak uji terakhir, Sm³
- **σ:** keraguan model hari itu, pecahan tanpa satuan
- **q̂:** perkiraan laju hari itu, Sm³/hari

### Langkah 4 dan 5: uji sumur dengan skor tertinggi, lalu perbarui model

Contoh dengan angka karangan, supaya logikanya terlihat:

| Sumur | Laju (Sm³/hari) | Keraguan | Hari sejak uji | Skor risiko (Sm³) |
| --- | --- | --- | --- | --- |
| A | 2.500 | 5% | 10 | 1.250 |
| B | 400 | 20% | 30 | **2.400** |
| C | 1.200 | 8% | 12 | 1.152 |

Sumur B diuji lebih dulu walaupun lajunya paling kecil, karena model paling ragu dan ujinya paling lama tertunda. Setelah diuji, skornya kembali nol.

### Hasil sementara

**ML hampir belum menambah apa pun di atas aturan sederhana**

Error laju minyak di antara uji (WAPE, %), lima sumur Volve 2009 sampai 2016, jumlah uji sama. Satu separator dipakai bergantian.

| Jarak antar uji di seluruh lapangan | Cara biasa | Aturan sederhana | Dengan ML |
| --- | --- | --- | --- |
| Tiap 6 hari | 9,2 | 7,9 | **7,8** |
| Tiap 12 hari | 12,7 | 10,4 | **9,8** |
| Tiap 20 hari | 14,2 | **12,5** | 12,8 |
| Tiap 30 hari | 20,3 | 15,8 | **15,4** |

“Cara biasa” menguji sumur bergiliran dan menganggap laju terakhir tetap. “Aturan sederhana” memakai fisika lalu memilih sumur dari laju × lama sejak uji, tanpa ML. Dibanding cara biasa, versi dengan ML menurunkan error 10 sampai 24%, tetapi hampir semua perbaikan itu sudah dicapai aturan sederhana. Versi ML di tabel memakai laju dari fisika, dan ML hanya memilih sumur. Koreksi ML pada laju (langkah 2) baru membantu pada jarak uji 30 hari.

Petunjuk perbaikannya jelas. Kalau laju cairan diketahui tepat, sisa error minyak turun sekitar 40 sampai 45%. Kalau hanya water cut yang diketahui tepat, error hampir tidak berubah kecuali pada jarak uji 30 hari. Jadi ML perlu diarahkan ke laju cairan, terutama kurva choke, karena bukaan choke dalam persen tidak sebanding lurus dengan luas alirannya.

## Data yang dibutuhkan

Untuk abstrak, satu file produksi harian Volve sudah cukup. Dataset lain memperkuat, bukan syarat.

### Sumber data

| Prioritas | Data | Isi | Dipakai untuk | Status |
| --- | --- | --- | --- | --- |
| Wajib | [Volve, data produksi harian](https://equinor.com/energy/volve-data-sharing) | 15.634 baris, 24 kolom, 2007 sampai 2016 | Latih dan uji model | Sudah dicoba dari salinan GitHub, perlu diunduh ulang dari Equinor |
| Disarankan | [ManyWells](https://arxiv.org/html/2604.23767v1) | 2.000 sumur simulasi, sekitar 1 juta titik data | Membuktikan metode di lebih dari lima sumur | Tautan unduh dan lisensi belum dicek |
| Wajib | [Studi Lapangan Langgak](https://journal.ipb.ac.id/jabm/article/download/62420/31603/364863) | 26 sumur, uji tidak rutin | Bukti masalah di Indonesia, dikutip saja | Sudah dibaca |
| Kalau ada | Data uji sumur dari dosen atau tempat KP | Lihat daftar di bawah | Bukti lokal | Harus dengan izin tertulis |

### Kolom yang diambil dari Volve

| Kolom | Arti | Satuan | Peran |
| --- | --- | --- | --- |
| DATEPRD | Tanggal produksi | hari | Urutan waktu |
| NPD\_WELL\_BORE\_NAME | Nama sumur | - | Pemisah sumur |
| FLOW\_KIND | Produksi atau injeksi | - | Ambil yang produksi |
| ON\_STREAM\_HRS | Jam alir | jam | Saring dan ubah ke laju 24 jam |
| AVG\_CHOKE\_SIZE\_P | Bukaan choke | % | Masukan fisika dan ML |
| DP\_CHOKE\_SIZE | Beda tekanan di choke | bar | Masukan fisika dan ML |
| AVG\_WHP\_P | Tekanan kepala sumur | bar | Masukan ML |
| AVG\_WHT\_P | Suhu kepala sumur | °C | Masukan ML, penanda water cut |
| BORE\_OIL\_VOL | Volume minyak | Sm³ | Target, hanya dibuka saat hari uji |
| BORE\_WAT\_VOL | Volume air | Sm³ | Target laju cairan dan water cut |
| BORE\_GAS\_VOL | Volume gas | Sm³ | Hitung GOR |

Aturan saring yang sudah dipakai: jam alir minimal 20, sumur F-5 dikeluarkan karena datanya hanya 160 hari. Hasilnya 7.249 hari data dari lima sumur.

### Yang tidak perlu diambil

Seismik, well log, model reservoir, dan data pemboran Volve tidak dipakai. Ukurannya sangat besar dan hanya menghabiskan waktu.

### Kalau bisa mendapat data lapangan

Minta riwayat uji sumur minimal satu tahun, tekanan dan suhu kepala sumur, bukaan choke, jenis pengangkatan, serta arus dan frekuensi pompa kalau sumurnya ESP. Nama lapangan dan sumur disamarkan.

## Penerapan di dunia kerja

Konsep ini bisa diterapkan, karena kedua komponennya sudah dipakai industri secara terpisah. Yang diusulkan tim adalah menyambungkannya untuk lapangan tua dengan uji terbatas.

| Komponen | Bukti di industri |
| --- | --- |
| Memperkirakan laju tanpa meter | VFM hibrida di [lapangan minyak Teluk Meksiko](https://onepetro.org/OTCONF/proceedings-abstract/23OTC/1-23OTC/519279), error rata-rata di bawah 10% terhadap uji sumur |
| Mengurutkan sumur yang diuji | ExxonMobil di [lebih dari 2.300 sumur Permian](https://www.researchgate.net/publication/397207145_An_Integrated_Approach_for_Scheduling_and_Validation_of_Steady-State_Production_Well_Tests_in_Unconventional_Wells) |
| Menutup celah antar uji di Indonesia | Tim ALI Pertamina Hulu Rokan, [juara 1 implementasi SKK Migas 2024](https://urbancity.co.id/penerapan-ai-hasilkan-nilai-tambah-rp128-triliun-dan-tingkatkan-produksi-migas/) |

**Pemakainya** adalah production engineer dan operator lapangan. Keluarannya satu daftar tiap pagi: sumur yang harus diuji, alasannya, dan perkiraan laju semua sumur.

### Syarat supaya jalan di lapangan

- **Sensor minimal:** tekanan kepala sumur, bukaan choke, dan suhu, tercatat setidaknya sekali sehari.
- **Riwayat uji:** beberapa uji lama per sumur untuk kalibrasi awal.
- **Orang tetap memutuskan:** alat ini memberi urutan, sedangkan engineer boleh menolaknya karena akses, cuaca, atau pekerjaan sumur.

### Batas terbesar

Rumus choke hanya cocok untuk sumur sembur alam atau gas lift. Banyak sumur tua di darat memakai ESP atau sucker rod pump, sehingga langkah 1 harus diganti dengan pump curve atau data pompa. Langkah 2 sampai 5 tetap sama. Sebutkan ini di abstrak sebagai rancangan modular, karena juri industri kemungkinan besar menanyakannya.

## Pembagian peran

Pembagian ini usulan dan boleh ditukar sesuai kekuatan masing-masing. Syarat resminya 2 sampai 3 orang dari universitas yang sama, jadi berdua sudah sah.

|  | Orang A: engineering dan naskah | Orang B: data dan model |
| --- | --- | --- |
| Tanggung jawab | Rumus choke, bukti masalah, dampak ekonomi, isi abstrak | Pembersihan data, simulasi uji, model ML, grafik |
| Alat | Excel, Google Docs template | Python (pandas, scikit-learn), GitHub privat |
| Hasil akhir | Abstrak PDF siap kirim | Kode yang bisa dijalankan ulang dan tabel hasil |
| Wajib memahami juga | Cara model dilatih dan diuji | Arti fisik tiap rumus |

Setiap Minggu, luangkan satu jam untuk saling menjelaskan bagian masing-masing tanpa catatan. Di final, tanya jawab bernilai 35%, jadi keduanya harus bisa menjawab semuanya.

## Jadwal sampai 5 Januari

**Keputusan soal ML harus diambil 30 Desember, sebelum menulis**

```mermaid
gantt
    dateFormat YYYY-MM-DD
    axisFormat %d/%m
    section Persiapan
    Pendaftaran dan data    :a1, 2026-12-22, 2d
    section Pemodelan
    Pembanding tanpa ML     :a2, 2026-12-24, 4d
    Perbaikan ML            :a3, 2026-12-28, 3d
    Keputusan arah          :crit, milestone, m1, 2026-12-30, 0d
    section Penulisan
    Tulis abstrak           :a4, 2026-12-31, 3d
    Uji baca dan rapikan    :a5, 2027-01-03, 2d
    Kirim                   :milestone, m2, 2027-01-04, 0d
    Batas resmi             :crit, milestone, m3, 2027-01-05, 0d
```

Perkiraan bebannya 2 sampai 3 jam per orang per hari. Dua hari libur sengaja dikosongkan sebagai cadangan.

### Selasa 22 Desember: kunci syarat

- [ ] **A:** cek status pendaftaran dan pembayaran di akun IPFEST. Kalau belum terdaftar, hubungi panitia hari ini juga
- [ ] **A:** tanyakan ke panitia soal aturan pemakaian AI dan bentuk kasus final
- [ ] **B:** unduh data produksi harian Volve dari Equinor, lalu buat folder bersama
- [ ] **Berdua:** baca dokumen ini dan sepakati peran

### Rabu 23 Desember: pahami masalah dan data

- [ ] **A:** baca studi Langgak dan dua makalah VFM, tulis lima kalimat ringkasan masing-masing
- [ ] **B:** saring data menjadi lima sumur, hasilnya harus 7.249 hari data
- [ ] **B:** buat grafik laju, choke, dan tekanan untuk tiap sumur

### Kamis 24 Desember: pembanding pertama

- [ ] **A:** hitung ulang contoh sumur F-14 di Excel sampai dapat 2.660,5 Sm³/hari
- [ ] **B:** simulasikan uji bergiliran dengan laju dianggap tetap. Error harus mendekati 9,2, 12,7, 14,2, dan 20,3%

### Jumat 25 Desember: libur

### Sabtu 26 Desember: fisika dan aturan sederhana

- [ ] **A:** plot laju cairan dibagi akar ΔP terhadap bukaan choke untuk tiap sumur. Bentuk kurvanya menunjukkan kesalahan rumus
- [ ] **B:** tambahkan rumus choke dan aturan laju × hari. Error harus mendekati 7,9, 10,4, 12,5, dan 15,8%

### Minggu 27 Desember: model pertama

- [ ] **A:** tulis draf bagian masalah dan cara kerja lama
- [ ] **B:** latih Gaussian Process sebagai koreksi fisika, hanya dari data uji yang sudah lewat
- [ ] **Berdua:** sesi saling menjelaskan, satu jam

### Senin 28 Desember: arahkan ML ke laju cairan

- [ ] **A:** ubah error laju menjadi barrel per hari dan rupiah, dengan asumsi harga yang ditulis jelas
- [ ] **B:** ganti bukaan choke linear dengan kurva choke hasil belajar, lalu latih ulang

### Selasa 29 Desember: uji dengan jujur

- [ ] **A:** tulis draf bagian hasil dan dampak dengan angka sementara
- [ ] **B:** uji pada empat jarak uji, lalu ulangi dengan satu sumur tidak ikut dilatih

### Rabu 30 Desember: keputusan arah

- [ ] **Berdua:** bandingkan ML dengan aturan sederhana, lalu pilih jalur di bagian Risiko dan titik keputusan
- [ ] **Berdua:** bekukan angka. Setelah hari ini tidak ada eksperimen baru

### Kamis 31 Desember: gambar

- [ ] **A:** buat diagram alur konsep untuk Appendix 1
- [ ] **B:** buat grafik hasil untuk Appendix 2 dan tabel data untuk Appendix 3

### Jumat 1 Januari: libur

### Sabtu 2 Januari: naskah lengkap

- [ ] **A:** satukan semua bagian ke template, sekitar 500 kata
- [ ] **B:** cocokkan setiap angka di naskah dengan keluaran kode

### Minggu 3 Januari: uji baca

- [ ] **Berdua:** minta dosen atau kakak tingkat membaca, lalu tanyakan apa masalah dan apa kebaruannya
- [ ] **A:** perbaiki kalimat yang tidak mereka pahami
- [ ] **B:** rapikan referensi gaya APA dan tautan dataset

### Senin 4 Januari: kirim

- [ ] **A:** hapus semua petunjuk merah, nama kampus, logo, dan email kampus
- [ ] **B:** periksa properti PDF, karena nama penulis dan kampus bisa tersimpan di sana
- [ ] **A:** simpan sebagai Hackathon\_IPFEST2027\_Abstract\_\[Team Name\].pdf
- [ ] **Berdua:** kirim sebelum pukul 20.00 dan simpan tangkapan layar buktinya

### Selasa 5 Januari: cadangan

Hanya untuk masalah teknis unggahan. Batas resminya pukul 23.59 WIB.

## Isi abstrak

Penilaian babak ini 80% isi (ringkas, relevan, lengkap, inovatif) dan 20% penyampaian. Targetkan sekitar 500 kata dalam bahasa Inggris.

| Bagian template | Batas kata | Target | Yang harus ada |
| --- | --- | --- | --- |
| Problem Identification, Objectives, and Scope | 50–100 | 85 | Uji sumur jarang di lapangan tua, bukti Langgak, tujuan ML, cakupan |
| Current Workflow & Proposed ML Approach | 100–200 | 170 | Uji bergiliran dan laju dianggap tetap, kelemahannya, lalu lima langkah usulan dan datanya |
| Expected Results and Preliminary Findings | 75–200 | 160 | Error dibanding dua pembanding, daftar sumur harian, batas hasil |
| Innovation and Impact | 50–100 | 85 | Keraguan model dipakai memilih sumur, dampak ke barrel dan biaya, rancangan modular |
| Appendix (opsional) | - | 3 buah | Alur ML, grafik hasil, tabel data. Tiap appendix harus dirujuk di teks |
| References | - | 5 sampai 8 | Gaya APA, dataset diberi tautan |

Tulis kebaruannya secara terbatas: menggabungkan VFM dan pemilihan sumur berbasis ketidakpastian untuk lapangan tua. Jangan menulis “pertama di dunia”, karena penjadwalan uji sumur otomatis sudah ada.

## Kesiapan babak final

Tingkat kesulitannya sedang untuk dua orang. Tidak disebutkan ada sesi membuat kode di tempat: produk dikerjakan dari rumah, sedangkan hari final berisi presentasi, demo langsung, dan tanya jawab di kampus ITB.

### Aturan yang menentukan

| Hal | Isi surat undangan |
| --- | --- |
| Kasus | Panitia memberi kasus dan dataset, data luar boleh ditambahkan |
| Hasil | Produk ML dari awal sampai akhir (kode dalam .zip atau .rar) dan presentasi .pptx |
| Penilaian | Isi 40%, presentasi dan demo 25%, tanya jawab 35% |
| Kuota | 7 tim terbaik, maksimal 2 tim dari universitas yang sama |
| Biaya finalis | Rp400.000 per orang tanpa penginapan, Rp700.000 lengkap |

Karena kasusnya ditentukan panitia, **ide abstrak belum tentu dipakai lagi di final.** Yang pasti terpakai adalah keterampilannya: membersihkan data, membuat pembanding, melatih model, dan menampilkan hasil.

### Seberapa sulit tiap bagian

| Pekerjaan | Kesulitan | Alasan |
| --- | --- | --- |
| Membersihkan data | Mudah | Pola kerjanya sama dengan Volve |
| Model fisika pembanding | Mudah sampai sedang | Dekat dengan kuliah teknik produksi |
| Model ML yang benar-benar unggul | Sulit | Belum tercapai di uji awal |
| Dashboard untuk demo | Sedang | Bisa memakai Streamlit |
| Tanya jawab | Sulit | Porsinya 35%, dan hanya ada dua orang untuk menjawab |

### Jadwal kalau lolos

| Waktu | Pekerjaan |
| --- | --- |
| 6–19 Januari | Rapikan kode menjadi template yang bisa dipakai ulang, latihan membuat dashboard kecil |
| 20 Januari | Pengumuman finalis, lalu bayar biaya finalis |
| 20–26 Januari | Kasus final keluar. Situs lomba menulis sampai 27 Januari |
| Minggu 1 | Pahami kasus, bersihkan data, buat pembanding sederhana |
| Minggu 2 dan 3 | Model utama dan pengujian |
| Minggu 4 | Dashboard, presentasi, lalu bekukan kode |
| 27 Februari, 23.59 WIB | Batas kirim kode dan presentasi |
| 28 Februari–17 Maret | Latihan presentasi dan bank pertanyaan juri |
| 18 Maret | Technical meeting, wajib hadir |
| 19 Maret | Hari final di ITB |
| 20 Maret | Gala dinner dan pengumuman juara |

Siapkan demo yang jalan tanpa internet, ditambah rekaman video sebagai cadangan. Kedua laptop harus bisa menjalankannya.

## Risiko dan titik keputusan

Keputusan terpenting jatuh pada 30 Desember. Ukurannya error laju minyak dibanding aturan sederhana pada empat jarak uji.

| Hasil 30 Desember | Jalur yang diambil |
| --- | --- |
| ML lebih baik minimal 10% di tiga dari empat jarak uji | Jadikan angka itu temuan utama abstrak |
| ML hanya setara | Laporkan perbaikan terhadap cara biasa, sebut aturan sederhana sebagai pembanding, dan jadikan peningkatan ML sebagai rencana kerja |
| ML lebih buruk, tetapi rentang keraguannya akurat | Geser fokus ke pemilihan sumur berbasis risiko, laju tetap dari fisika |

Jangan sembunyikan pembanding sederhana. Juri industri hampir pasti menanyakannya, dan angka jujur lebih mudah dipertahankan.

### Risiko lain

- **Tim belum terdaftar.** Pendaftaran sudah tutup sejak 11 Desember, jadi semua langkah lain bergantung pada jawaban panitia.
- **Aturan AI tidak jelas.** Tidak ada aturan pemakaian AI di booklet maupun surat undangan. Tanyakan, lalu tulis abstrak dengan kalimat sendiri.
- **Bocor masa depan.** Model hanya boleh melihat data sebelum hari yang diprediksi. Kesalahan ini membuat hasil tampak bagus padahal salah.
- **Lima sumur terlalu sedikit.** Coba ManyWells kalau aksesnya terbuka, dan tulis keterbatasan ini di abstrak.
- **Persaingan di kampus sendiri.** Hanya dua tim per universitas yang bisa ke final.
- **Hanya dua orang.** Kalau aturan mengizinkan penambahan, orang ketiga yang kuat di pemrograman sangat membantu untuk demo.

## Sumber

- [Surat undangan Hackathon IPFEST 2027](https://drive.google.com/drive/folders/1xEFBlaKNaA5fBX9NMMAEOk0xljg7FGIZ?usp=sharing): aturan, penilaian, biaya, dan tanggal
- [Halaman lomba di situs IPFEST](https://ipfest2027.com/competitions/hackathon-competition.html): jadwal
- [Template abstrak](https://docs.google.com/document/d/1D0qzuB7hZOlawHvezMeLVtEC8cQgAtmxFOo4Mn2KgJc/edit?usp=drive_link): bagian dan batas kata
- [Bank ide dan proses eliminasi](./Bank_Ide_Hackathon_IPFEST_2027.md): asal ide ini
- [Studi Lapangan Langgak](https://journal.ipb.ac.id/jabm/article/download/62420/31603/364863), Wicaksono dkk., 2025
- Kode uji cepat memakai [salinan data Volve di GitHub](https://github.com/vandisk1990/wellbywell)

Baru dibaca dari cuplikan pencarian, jadi buka dulu sebelum dikutip: makalah VFM Teluk Meksiko, penjadwalan ExxonMobil, dan ManyWells.
