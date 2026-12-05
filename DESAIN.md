# Panduan desain: Papan Survei Fasilkom

Semua halaman memakai tampilan yang sama: **papan mading biru tua dengan kertas yang ditempel**.
Supaya seragam, **jangan bikin warna/huruf sendiri**. Pakai template dan class di bawah ini.

## File bersama (jangan diubah tanpa kabar grup)

| File | Isi |
|---|---|
| `project/app/templates/app/base.html` | Kerangka halaman: font, header kertas kuning, `<main>` |
| `project/app/static/app/base.css` | Warna, huruf, tombol, kolom isian, lembar kertas form |

Butuh CSS khusus halamanmu? Buat file sendiri, misalnya `static/app/login.css`, lalu pasang lewat `{% block head %}`.

## Cara bikin halaman baru

```html
{% extends 'app/base.html' %}
{% load static %}

{% block title %}Masuk | Papan Survei{% endblock %}
{% block banner %}Masuk{% endblock %}

{% block content %}
<form class="sheet" method="post">
    {% csrf_token %}
    <h2>Masuk ke akunmu</h2>

    <label class="field">
        <span>Email UI</span>
        <input type="email" name="email" required>
    </label>
    <label class="field">
        <span>Kata sandi</span>
        <input type="password" name="password" required>
    </label>

    <p class="form-error"></p>

    <div class="sheet-actions">
        <button type="submit" class="btn btn-navy">Masuk</button>
    </div>
</form>
{% endblock %}
```

Lalu di `views.py`: `return render(request, 'app/nama_halaman.html')`, dan daftarkan di `urls.py`.

### Block yang bisa diisi

| Block | Untuk apa |
|---|---|
| `title` | Judul di tab browser |
| `banner` | Tulisan besar di kertas kuning (default: Papan Survei Fasilkom) |
| `header_extra` | Teks atau tombol di samping banner |
| `head` | CSS/JS khusus halaman |
| `content` | Isi utama halaman |
| `after_main` | Dialog/popup |

## Class yang sudah tersedia

| Class | Hasil |
|---|---|
| `btn btn-yellow` | Tombol kuning (aksi utama di atas papan biru) |
| `btn btn-navy` | Tombol biru tua (aksi utama di atas kertas) |
| `btn btn-plain` | Tombol garis (Batal, Kembali) |
| `field` | Label + kotak isian. Tulis: `<label class="field"><span>Label</span><input></label>` |
| `row` | Dua kolom isian berdampingan (otomatis satu kolom di HP) |
| `sheet` | Lembar kertas putih untuk form |
| `sheet-actions` | Baris tombol di bawah form, rata kanan |
| `form-error` | Pesan error merah |
| `board-intro` | Teks pengantar di header |

## Warna

| Nama | Kode | Dipakai untuk |
|---|---|---|
| Biru tua | `#14264a` | Latar papan, tulisan di kertas |
| Biru gelap | `#0d1a35` | Bayangan, strip pencarian |
| Kuning | `#f5c842` | Banner, tombol utama, kertas kuning |
| Kertas | `#fffef8` | Kertas putih, kotak isian |
| Merah | `#b42318` | Error dan pin |

Di CSS, pakai nama variabelnya: `var(--navy)`, `var(--navy-deep)`, `var(--yellow)`, `var(--paper)`, `var(--danger)`.

## Huruf

- **Anton**: judul besar (banner, judul form). Pakai `font-family: var(--font-poster)`.
- **Atkinson Hyperlegible**: semua teks lain (sudah otomatis).

## Aturan kecil

- Teks tombol = apa yang terjadi: "Masuk", "Tempel di papan", bukan "Submit".
- Pesan error bilang apa yang salah dan cara memperbaikinya.
- Jangan pakai gradient warna-warni atau bayangan abu-abu lembut; bayangan di sini selalu biru gelap padat.
