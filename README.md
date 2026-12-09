# CSurvey

### Papan Survei Fasilkom

Website untuk mencari responden survei. Peneliti memasang survei Google Form, lalu mahasiswa lain mengisinya dan mendapat poin. Ini proyek tugas kelompok DDP-1 (Kelompok 8) di Fasilkom UI, dibuat dengan Python dan Django.

## Deskripsi

Mencari responden sering jadi bagian tersulit dalam penelitian mahasiswa. Website ini mempertemukan dua pihak:

- **Peneliti** memasang survei dan membayar paket sesuai lama pengisian.
- **Responden** mencari survei, mengisinya di Google Form, lalu memasukkan kode penyelesaian untuk mendapat poin.

Satu akun bisa jadi peneliti sekaligus responden. **Semua uang dan poin hanya simulasi** (1 poin = Rp1), tidak ada pembayaran sungguhan.

## Fitur

- Daftar, masuk, keluar, dan halaman profil (saldo poin, survei yang dipasang, riwayat klaim).
- Papan survei dengan pencarian dan filter prodi atau angkatan.
- Pasang survei. Lama pengisian dihitung otomatis dari jumlah soal, dan harga paket tampil sebelum membayar.
- Klaim poin dengan kode penyelesaian.
- Dana diatur otomatis: pembagian bayaran, bonus untuk survei yang sepi, dan pengembalian uang (refund) kalau target tidak tercapai.

## Teknologi yang dipakai dan alasannya

| Teknologi | Kegunaan | Kenapa dipilih |
| --- | --- | --- |
| Python | Semua logika di sisi server | Bahasa yang kami pelajari di DDP-1, jadi teori kuliah langsung dipraktikkan. |
| Django | Kerangka website (login, halaman, API, halaman admin) | Sudah punya sistem login yang aman dan perlindungan keamanan bawaan, jadi kami tidak perlu membuatnya dari nol. |
| Database SQLite | Menyimpan survei, dana, dan klaim | Tidak perlu instal apa-apa karena hanya satu file. Django mengaksesnya lewat kelas Python, jadi tidak perlu menulis SQL. |
| API JSON dan `fetch` | Halaman berkomunikasi dengan server tanpa reload | API adalah "pintu" tempat halaman mengirim dan menerima data. Dengan ini daftar survei dan klaim terasa langsung. Perhitungan tetap di server, jadi tidak bisa diakali dari browser. |
| HTML, CSS, JavaScript biasa | Tampilan | Ringan dan sesuai materi dasar. |
| `dana.py` (Python murni) | Semua hitungan uang | Tidak bergantung pada Django, jadi mudah dites sendiri. |

## Dependensi

Semua ada di `requirements.txt`:

| Paket | Versi | Fungsi |
| --- | --- | --- |
| Django | 6.1.4 | Kerangka website utama. |
| asgiref | 3.13.0 | Paket pendukung Django. |
| sqlparse | 0.6.1 | Paket pendukung Django untuk database. |
| tzdata | 2026.6 | Data zona waktu (penting di Windows). |

Selain itu butuh **Python 3.12 atau lebih baru** dan Git.

## Cara instalasi

1. Ambil proyeknya:
   ```bash
   git clone https://github.com/Carroties/proyek-kelompok-8-ddp1.git
   cd proyek-kelompok-8-ddp1
   ```
2. Buat virtual environment (ruang khusus untuk paket proyek ini), lalu aktifkan:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   ```
3. Pasang dependensi:
   ```bash
   pip install -r requirements.txt
   ```
4. Siapkan database:
   ```bash
   cd project
   python manage.py migrate
   ```

## Cara menjalankan

Masuk ke folder `project`, lalu jalankan:

```bash
python manage.py runserver
```

Buka `http://127.0.0.1:8000/` di browser. Untuk berhenti, tekan `Ctrl + C`.

Cara mencoba:
1. Klik **Daftar** dan buat dua akun, misalnya satu peneliti dan satu responden.
2. Masuk dengan akun pertama, lalu pasang survei. Isi jumlah soal, pilih paket, isi kode penyelesaian, dan deadline minimal 7 hari.
3. Keluar, masuk dengan akun kedua, cari survei itu, lalu masukkan kode di kotak **Klaim insentif**.
4. Lihat saldo poin di bagian atas halaman dan di **Profil**.

Halaman admin (boleh dilewati): jalankan `python manage.py createsuperuser`, lalu buka `http://127.0.0.1:8000/admin/`.

## Menjalankan tes

Masuk ke folder `project`, lalu:

```bash
python manage.py test
```

| File tes | Yang dites |
| --- | --- |
| `app/test_dana.py` | Hitungan dana: harga paket, bonus, refund, dan uang selalu pas. |
| `app/test_klaim.py` | Klaim: kode benar, tidak bisa dua kali, bukan survei sendiri, belum login, salah 3 kali terkunci, kuota penuh, deadline lewat. |
| `app/tests.py` | Akun, halaman, dan API survei. |

## Cara kerja dana

Semua hitungan ada di `project/app/dana.py`. File `project/app/layanan_dana.py` menghubungkannya ke database.

**1. Peneliti membayar paket.** Lama pengisian dihitung dari jumlah soal. Harga paket = harga per responden × target responden.

| Lama pengisian | Harga per responden | Poin dasar (70%) | Dana bonus | Bagian kas | Target yang bisa dipilih |
| --- | --- | --- | --- | --- | --- |
| 1–5 menit | Rp500 | 350 | 10% | 20% | 100, 200, 300 |
| 6–10 menit | Rp1.000 | 700 | 15% | 15% | 50, 100, 200, 300 |
| Lebih dari 10 menit | Rp1.500 | 1.050 | 20% | 10% | 50, 100, 200 |

**2. Responden mengisi.** Setiap kode yang benar memberi poin dasar.

**3. Bonus untuk survei yang sepi (push).** Setiap daftar survei atau profil dibuka, website mengecek semua survei. Kalau sisa waktu tinggal 5 hari atau kurang, website menebak apakah target akan tercapai:

```text
laju     = jumlah klaim 3 hari terakhir ÷ 3
tebakan  = yang sudah terisi + laju × sisa hari
push jika tebakan < 90% target
```

Survei yang di-push naik ke urutan atas dan responden berikutnya dapat **poin dasar + bonus**. Bonus per orang = dana bonus ÷ sisa slot (minimal 150, maksimal sebesar poin dasar). Push hanya terjadi sekali.

**4. Survei selesai** saat kuota penuh atau deadline lewat. Kalau target tidak tercapai, peneliti mendapat refund:

```text
refund = harga − bagian kas − total poin yang sudah dibayarkan
```

Responden yang sudah mengisi tetap dibayar. Bagian kas tidak dikembalikan.

**5. Kas cadangan.** Kas website dimulai dari Rp100.000 dan bertambah dari bagian kas tiap paket. Kas dipakai kalau dana bonus kurang dari bonus minimum. Uang kas yang sudah dijanjikan dikunci supaya tidak terpakai dua kali.

## Fitur klaim poin

Setelah mengisi Google Form, responden mendapat kode dari peneliti, lalu memasukkannya di kotak **Klaim insentif**. Kalau kode benar, poin langsung masuk (poin dasar, ditambah bonus kalau survei sedang di-push).

**Syarat klaim** (dicek berurutan di `project/app/klaim.py`):
1. Harus login.
2. Tidak boleh klaim survei sendiri.
3. Survei harus masih aktif: punya data dana dan kode, belum selesai, belum lewat deadline, dan kuota belum penuh.
4. Satu akun hanya bisa klaim satu kali per survei.
5. Salah kode maksimal 3 kali. Setelah itu terkunci untuk survei tersebut.

**Alur teknisnya:**
- Halaman (`surveys.js`) mengirim kode ke `POST /api/surveys/<id>/klaim/` memakai `fetch` dan token CSRF (token keamanan Django).
- Fungsi `claim_api` di `views.py` meneruskannya ke `proses_klaim` di `klaim.py`, lalu membalas JSON `{ok, pesan, poin, sisa_coba}`.
- `proses_klaim` memakai `transaction.atomic()` dan `select_for_update()`. Artinya kalau dua klaim masuk bersamaan, database memprosesnya satu per satu sehingga kuota tidak terhitung dobel.
- Hitungan poin tetap di `dana.py` (fungsi `beri_poin`). `klaim.py` hanya menjadi penghubung ke database.
- Kode penyelesaian tidak pernah dikirim ke browser.

## Struktur proyek

```text
├── README.md
├── CHANGELOG.md
├── DESAIN.md                  # panduan tampilan
├── requirements.txt           # daftar dependensi
├── index.html, login.html,    # prototipe awal, tidak dipakai Django
│   app.js, style.css
└── project/
    ├── manage.py
    ├── project/               # pengaturan Django
    └── app/
        ├── models.py          # Survey, Dana, Kas, Klaim
        ├── views.py           # halaman dan API
        ├── urls.py            # daftar alamat
        ├── dana.py            # hitungan dana (Python murni)
        ├── layanan_dana.py    # push dan refund ke database
        ├── klaim.py           # logika klaim poin
        ├── admin.py
        ├── templates/app/     # halaman HTML
        ├── static/app/        # CSS dan JavaScript
        ├── migrations/        # riwayat struktur database
        └── test_dana.py, test_klaim.py, tests.py
```

## Keterbatasan

- Uang dan poin hanya simulasi. Belum ada penarikan atau pembayaran sungguhan.
- Kode penyelesaian bisa dibagikan antarteman. Risikonya kami kurangi dengan satu klaim per akun, larangan klaim survei sendiri, dan batas 3 kali salah.
- Refund dihitung otomatis saat survei selesai, tapi belum disimpan sebagai saldo peneliti.
- Website masih mode pengembangan (`DEBUG = True`). SQLite cukup untuk demo di komputer sendiri, bukan untuk pemakaian besar.
- Profil baru berisi nama dan email. Urutan survei berdasarkan kecocokan profil belum ada.

## Tim

Kelompok 8, DDP-1 Fasilkom UI:

- Ashraf Abdullah Achmad
- Keith Joseph Julianto Karwur
- Khanza Mahya Sasikirana

---

Tugas Proyek DDP-1
