# Papan Survei Fasilkom

Website tempat mahasiswa Fasilkom UI yang sedang meneliti bisa **mencari responden** untuk survei Google Form mereka, dan mahasiswa lain bisa **mengisi survei dan mendapat poin**. Proyek tugas kelompok DDP-1 (Kelompok 8), ditulis dengan Python dan Django.

## Deskripsi

Mencari responden sering jadi bagian tersulit dari penelitian mahasiswa. Papan Survei mempertemukan dua pihak:

- **Peneliti** memasang survei (judul, link Google Form, kriteria responden, jumlah soal, target responden, deadline) lalu membayar paket sesuai estimasi waktu pengisian.
- **Responden** mencari survei lewat kolom pencarian dan filter prodi atau angkatan, mengisi Google Form, lalu memasukkan kode penyelesaian untuk mendapat poin.

Satu akun bisa menjadi peneliti sekaligus responden. **Semua uang dan poin bersifat simulasi** (1 poin = Rp1), tidak ada pembayaran sungguhan.

## Fitur

- Daftar, masuk, keluar, dan profil (nama, email, saldo poin, survei yang dipasang beserta progresnya, riwayat klaim).
- Papan survei dengan pencarian judul atau peneliti dan filter program studi dan angkatan.
- Pasang survei: estimasi waktu dihitung otomatis dari jumlah soal, harga paket tampil sebelum membayar.
- Klaim insentif dengan kode penyelesaian (lihat bagian [Fitur klaim insentif](#fitur-klaim-insentif)).
- Pengelolaan dana otomatis: pembagian bayaran peneliti, bonus **push** untuk survei yang tertinggal, dan **refund** jika target tidak tercapai (lihat [Mekanisme dana](#mekanisme-dana)).

## Teknologi dan alasan pemilihannya

| Teknologi | Dipakai untuk | Alasan |
| --- | --- | --- |
| Python | Seluruh logika dan backend | Bahasa yang kami pelajari di DDP-1, sehingga teori kuliah langsung dipraktikkan. |
| Django | Kerangka web: akun, halaman, API, halaman admin | Sudah menyediakan sistem login dan kata sandi yang aman, perlindungan CSRF, dan ORM. Kami tidak perlu menulis ulang bagian yang rawan salah. |
| Database SQLite (lewat ORM Django) | Menyimpan survei, dana, kas, dan klaim | Tanpa instalasi tambahan karena berupa satu file, cukup untuk skala proyek. ORM memungkinkan kami memakai kelas Python, bukan menulis SQL manual. |
| API JSON (`/api/surveys/`) dan `fetch` | Menghubungkan halaman dengan server tanpa memuat ulang halaman | Daftar survei, pasang survei, estimasi harga, dan klaim terasa langsung. Logika tetap di server sehingga tidak bisa dimanipulasi dari browser. |
| HTML, CSS, JavaScript (tanpa framework) | Tampilan papan survei | Ringan dan sesuai materi dasar. Cukup untuk halaman yang kami butuhkan. |
| Modul Python murni `dana.py` | Semua perhitungan uang | Tidak bergantung pada Django atau database, sehingga rumusnya bisa dites cepat dan terpisah. |

## Dependensi

Seluruh dependensi ada di `requirements.txt`:

| Paket | Versi | Fungsi |
| --- | --- | --- |
| Django | 6.1.4 | Kerangka web utama. |
| asgiref | 3.13.0 | Dependensi Django untuk antarmuka server ASGI. |
| sqlparse | 0.6.1 | Dependensi Django untuk mengolah SQL pada migrasi database. |
| tzdata | 2026.6 | Data zona waktu (dibutuhkan terutama di Windows). |

Kebutuhan lain: **Python 3.12 atau lebih baru** (kami mengembangkan dengan Python 3.14) dan Git.

## Instalasi

1. Unduh proyek:
   ```bash
   git clone https://github.com/Carroties/proyek-kelompok-8-ddp1.git
   cd proyek-kelompok-8-ddp1
   ```
2. Buat virtual environment dan aktifkan:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```
3. Pasang dependensi:
   ```bash
   pip install -r requirements.txt
   ```
4. Siapkan database (dari folder `project`):
   ```bash
   cd project
   python manage.py migrate
   ```

## Cara menjalankan

Dari folder `project`:

```bash
python manage.py runserver
```

Buka `http://127.0.0.1:8000/` di browser. Hentikan server dengan `Ctrl + C`.

Alur mencoba:
1. Buka **Daftar** dan buat dua akun (misalnya satu peneliti, satu responden), masuk dengan akun pertama.
2. Klik **Pasang survei**, isi jumlah soal, pilih paket, kode penyelesaian, dan deadline minimal 7 hari, lalu tempel survei.
3. Keluar, masuk dengan akun kedua, cari survei di papan, lalu masukkan kode di kotak **Klaim insentif**.
4. Lihat saldo poin di header dan halaman **Profil**.

Halaman admin (opsional): buat akun dengan `python manage.py createsuperuser`, lalu buka `http://127.0.0.1:8000/admin/`.

## Menjalankan tes

Dari folder `project`:

```bash
python manage.py test
```

| Berkas tes | Isi |
| --- | --- |
| `app/test_dana.py` | Estimasi waktu, harga paket, bonus push, refund, dan pemeriksaan bahwa uang selalu seimbang di semua paket. |
| `app/test_klaim.py` | 7 tes klaim: kode benar, tidak bisa dua kali, bukan survei sendiri, belum login, salah 3 kali terkunci, kuota penuh, deadline lewat. |
| `app/tests.py` | Akun, halaman, API survei, estimasi, dan perlindungan CSRF. |

## Mekanisme dana

Semua perhitungan ada di `project/app/dana.py` (Python murni). `project/app/layanan_dana.py` menghubungkannya ke database.

**1. Peneliti membayar paket.** Estimasi waktu dihitung dari jumlah soal (pilihan 10 detik, skala 8, grid 8, isian singkat 20, esai 60). Harga paket = harga per responden × target.

| Estimasi | Harga per responden | Poin dasar (70%) | Dana push | Kas cadangan | Target yang tersedia |
| --- | --- | --- | --- | --- | --- |
| 1–5 menit | Rp500 | 350 | 10% | 20% | 100, 200, 300 |
| 6–10 menit | Rp1.000 | 700 | 15% | 15% | 50, 100, 200, 300 |
| Lebih dari 10 menit | Rp1.500 | 1.050 | 20% | 10% | 50, 100, 200 |

**2. Responden mengisi.** Setiap kode yang benar memberi poin dasar.

**3. Push bila survei tertinggal.** Setiap daftar survei atau profil dibuka, website mengecek semua survei. Saat sisa waktu tinggal 5 hari atau kurang, laju pengisian dihitung dari klaim 3 hari terakhir:

```text
proyeksi = terisi + laju × sisa hari
push jika proyeksi < 90% target
```

Survei yang di-push naik ke urutan atas dengan label "Segera Berakhir". Bonus per responden = `dana push ÷ sisa slot` (minimal 150, maksimal sebesar poin dasar), sehingga responden berikutnya mendapat poin dasar + bonus. Push hanya terjadi sekali.

**4. Selesai.** Survei selesai saat kuota penuh atau deadline lewat. Jika target tidak tercapai, peneliti menerima refund:

```text
refund = harga − bagian kas − total poin yang sudah diberikan
```

Responden yang sudah mengisi tetap dibayar, dan bagian kas tidak dikembalikan.

**5. Kas cadangan.** Kas website bermodal awal Rp100.000 dan bertambah dari bagian kas tiap paket. Kas dipakai untuk menutup kekurangan bonus minimum, dan jumlah yang sudah dijanjikan dikunci supaya tidak dipakai dua kali. Jika kas tidak cukup, bonus hanya sebesar dana push yang tersedia.

## Fitur klaim insentif

Setelah mengisi Google Form, responden mendapat kode penyelesaian dari peneliti, lalu memasukkannya di kotak **Klaim insentif** pada kertas survei. Jika kode benar, responden langsung mendapat poin (poin dasar, ditambah bonus jika survei sedang di-push). Saldo poin tampil di header dan profil.

**Syarat klaim** (dicek berurutan di `project/app/klaim.py`):
1. Harus login.
2. Tidak bisa klaim survei milik sendiri (kotak klaimnya juga disembunyikan di halaman).
3. Survei harus aktif: punya data dana dan kode, belum selesai, belum lewat deadline, kuota belum penuh.
4. Satu akun hanya bisa klaim satu survei sekali.
5. Salah kode maksimal 3 kali, setelah itu terkunci untuk survei itu.

**Alur teknis:**
- Halaman (`surveys.js`) mengirim kode ke API `POST /api/surveys/<id>/klaim/` memakai `fetch` dan token CSRF.
- View `claim_api` (`views.py`) meneruskannya ke `proses_klaim` (`klaim.py`), lalu membalas JSON `{ok, pesan, poin, sisa_coba}`.
- `proses_klaim` memakai `transaction.atomic()` dan `select_for_update()` supaya dua klaim yang masuk bersamaan tidak membuat kuota terhitung ganda.
- Perhitungan poin tetap di `dana.py` (fungsi `beri_poin`). `klaim.py` hanya menjembatani database dan `dana.py`.
- Kode penyelesaian tidak pernah dikirim ke browser (tidak ada di `serialize_survey`).

## Struktur proyek

```text
├── README.md
├── CHANGELOG.md
├── DESAIN.md                      # panduan tampilan bersama
├── requirements.txt               # dependensi
├── index.html, login.html,        # prototipe halaman statis awal
│   app.js, style.css              #   (tidak dipakai aplikasi Django)
└── project/
    ├── manage.py
    ├── project/                   # pengaturan Django (settings, urls)
    └── app/
        ├── models.py              # Survey, Dana, Kas, Klaim
        ├── views.py               # halaman dan API
        ├── urls.py                # daftar alamat
        ├── dana.py                # algoritma dana (Python murni)
        ├── layanan_dana.py        # push dan refund ke database
        ├── klaim.py               # logika klaim insentif
        ├── admin.py
        ├── templates/app/         # halaman HTML
        ├── static/app/            # CSS dan JavaScript
        ├── migrations/            # riwayat struktur database
        └── test_dana.py, test_klaim.py, tests.py
```

## Keterbatasan

- Uang dan poin hanya simulasi, belum ada penarikan atau pembayaran sungguhan.
- Kode penyelesaian bisa dibagikan antarteman. Kami batasi dengan satu klaim per akun, tidak boleh klaim survei sendiri, dan maksimal 3 kali salah kode.
- Refund dihitung otomatis saat survei selesai, tetapi belum dicatat sebagai saldo peneliti.
- Pengaturan masih mode pengembangan (`DEBUG = True`), dan SQLite cocok untuk demo lokal, bukan untuk hosting skala besar.
- Profil pengguna baru berisi nama dan email. Pengurutan survei berdasarkan kecocokan profil belum ada.

## Tim

Kelompok 8, DDP-1 Fasilkom UI:

- Ashraf Abdullah Achmad
- Keith Joseph Julianto Karwur
- Khanza Mahya Sasikirana
