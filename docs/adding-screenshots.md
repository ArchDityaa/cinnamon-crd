# Menambahkan screenshot ke README

README repo ini sudah punya galeri **Tangkapan layar (Cinnamon 26)** di
`README.md` / `README.en.md` dengan gambar di `docs/images/cinnamon-*.png`.
Panduan ini menjelaskan cara mengambil screenshot baru dari sesi Chrome Remote
Desktop dan memasukkannya ke repo.

---

## 1. Ambil screenshot di dalam sesi CRD

Semua perintah dijalankan di terminal sesi desktop (Cinnamon 26 / GNOME):

| Cara | Perintah / tombol |
|---|---|
| Tombol | <kbd>Print Screen</kbd> (seluruh layar) atau <kbd>Alt</kbd>+<kbd>Print</kbd> (jendela aktif) |
| GUI | Tekan <kbd>Super</kbd> → cari **Screenshot** |
| Terminal | `gnome-screenshot -f ~/Pictures/desktop.png` |
| Terminal (ImageMagick) | `import -window root ~/Pictures/desktop.png` |
| Terminal (delay 5 dtk) | `sleep 5; gnome-screenshot -f ~/Pictures/overview.png` |

Tips untuk Cinnamon 26:

- **Gunakan workspace kosong** (`Ctrl+Alt+Down` atau `wmctrl -s 2`) supaya
  jendela OpenCode/terminal sesi tidak ikut terpotret — layar itu bisa memuat
  percakapan atau token pribadi.
- **Jauhkan kursor dari panel dan widget** sebelum menangkap layar, misalnya
  `xdotool mousemove 600 700`, agar tooltip jam tidak muncul.
- Widget **Conky** (kanan atas) dan **Cava Visualizer** (kiri bawah) selalu
  tampil di setiap workspace; jendela aplikasi bisa dipindah/di-resize agar
  keduanya tetap terlihat.
- Untuk shot Nemo + htop seperti di README: buka repo dengan
  `nemo --no-desktop ~/work/gnome-crd/gnome-crd` lalu `Ctrl+2` (list view);
  terminal: `gnome-terminal --window --title htop -- bash -c 'htop; exec bash'`.
- Untuk **Cinnamon Settings → Themes**: `cinnamon-settings themes`.
- Untuk **menu aplikasi**: klik tombol menu di kiri bawah panel, tunggu menu
  terbuka, lalu potret layar.

---

## 2. Bawa keluar dari sesi CRD

Runner akan mati saat sesi berakhir, jadi **gambar harus dipindahkan sebelum
logout**. Pilih salah satu:

### Cara A — lewat Chrome di dalam sesi (paling mudah, tanpa token)

1. Buka Google Chrome **di dalam sesi CRD**.
2. Masuk ke repo GitHub Anda → buka file `README.md` → klik ikon pensil
   (**Edit this file**).
3. Dari File Manager, **drag & drop** file PNG dari `~/Pictures` ke dalam area
   teks editor. GitHub akan meng-upload dan menyisipkan link
   `https://user-images.githubusercontent.com/...` secara otomatis.
4. Simpan (commit) langsung ke `main`.

Cara ini tidak butuh PAT dan tidak perlu `git` sama sekali.

### Cara B — lewat git + GitHub CLI / Personal Access Token

```bash
git clone https://github.com/<USER>/gnome-crd.git
cd gnome-crd
cp ~/Pictures/*.png docs/images/
git checkout -b docs/screenshots
git add docs/images/*.png
git commit -m "docs: tambah screenshot desktop"
git push -u origin docs/screenshots
# lalu buka Pull Request di GitHub
```

Jika memakai `git push` biasa dan diminta password, masukkan **Personal Access
Token** (scope `repo`) — bukan password akun. Buat di
<https://github.com/settings/tokens>. Jika sudah `gh auth login`, cukup
`git push` (kredensial diambil dari `gh`).

### Cara C — kirim ke pemelihara repo

Lampirkan gambar ke chat/issue/PR, lalu pemelihara repo yang memasangnya.

---

## 3. Standar gambar

Supaya README tetap cepat di-load dan terlihat rapi:

- **Format:** PNG (default `gnome-screenshot`) atau WebP.
- **Lebar:** maksimal ~1600 px (CRD Cinnamon berjalan 1024x768, jadi sudah pas).
- **Ukuran file:** usahakan < 500 KB per gambar.
- **Lokasi:** `docs/images/`.
- **Penamaan:** huruf kecil, pakai tanda hubung.

Gambar yang sudah terpasang di README:

| Nama file | Isi |
|---|---|
| `docs/images/cinnamon-desktop.png` | Desktop Cinnamon 26 bersih: wallpaper Catppuccin, widget Conky (kanan atas) + Cava Visualizer (kiri bawah) |
| `docs/images/cinnamon-menu.png` | Menu aplikasi Cinnamon dengan tema Catppuccin |
| `docs/images/cinnamon-themes.png` | Cinnamon Settings → Themes (Catppuccin Macchiato + Mauve, Zafiro Nord Dark Black) |
| `docs/images/cinnamon-nemo.png` | Nemo menampilkan isi repo `gnome-crd` |
| `docs/images/cinnamon-htop.png` | Terminal Catppuccin menjalankan `htop` di samping widget desktop |

Slot lama yang belum terisi (opsional, untuk GNOME 24.04 / Wayland):

| Nama file | Isi yang disarankan |
|---|---|
| `docs/images/desktop.png` | Desktop GNOME dengan tema Catppuccin |
| `docs/images/overview.png` | GNOME **Activities / overview** (menunjukkan animasi hidup) |
| `docs/images/apps.png` | VS Code dan/atau Chrome sedang dipakai |
| `docs/images/access-page.png` | Halaman `remotedesktop.google.com/access` dengan device **gnome** |
| `docs/images/safe-upgrade.png` | Terminal menjalankan `sudo safe-upgrade` |

Screenshot `access-page.png` diambil dari komputer lokal (bukan dari sesi), cukup
browser + halaman Remote Access.

---

## 4. Tambah ke galeri README

Galeri aktif ada di bagian **Tangkapan layar (Cinnamon 26)** pada `README.md`
dan **Screenshots (Cinnamon 26)** pada `README.en.md`. Setelah file gambar ada
di `docs/images/`:

1. Tambahkan baris `<img src="docs/images/..." alt="..." width="400">` (atau
   `width="820"` untuk gambar utama) beserta `<sub>` keterangan di tabel galeri.
2. Perbarui tabel "Gambar yang sudah terpasang" di dokumen ini.
3. Commit dan push.

Untuk mengganti gambar yang sudah ada, cukup timpa file dengan nama yang sama
(tidak perlu mengubah README).

---

## 5. Tautan langsung (tanpa file)

Kalau tidak mau menaruh file di repo, Anda bisa memakai URL hasil upload GitHub
(`https://user-images.githubusercontent.com/...`) langsung di dalam blok
`<img src="...">`. Cara A di atas menghasilkan URL seperti itu secara otomatis.
