# WebGIS Kesesuaian Lahan Kopi Robusta di Provinsi Lampung

## Profil sistem pendukung keputusan (DSS)

| Komponen | Jawaban berdasarkan proyek |
|---|---|
| Wilayah studi | Provinsi Lampung, mencakup 13 kabupaten dan 2 kota. |
| Unit analisis | Kesesuaian dihitung per sel raster. Peta acuan memakai sel 100 m, sedangkan analisis tahunan memakai 27.322 sel valid berukuran 0,01° (sekitar 1,1 km). Unit keputusan adalah kabupaten/kota. |
| Masalah yang dijawab | Kabupaten/kota mana di Lampung yang perlu diprioritaskan untuk pengembangan kebun kopi robusta berdasarkan proporsi lahan yang sesuai pada tahun yang dipilih? |
| Pengguna keputusan | Dinas Perkebunan dan Bappeda untuk menentukan prioritas wilayah perluasan kebun, peremajaan tanaman, dan bantuan bibit. Penyuluh, kelompok tani, dan koperasi dapat menggunakan hasilnya untuk membahas prioritas setempat. |
| Objek digitasi | Objek utama untuk keputusan adalah wilayah administrasi kabupaten/kota. WebGIS juga menampilkan titik pos hujan, garis curah hujan, poligon zona hujan, dan poligon kelas kesesuaian. |
| Jumlah objek digitasi | **15 fitur wilayah administrasi**. Jika yang diminta adalah seluruh fitur vektor pada lapisan yang tersedia di WebGIS, jumlahnya **1.053 fitur**. Rinciannya ada di bawah. |
| Metode analisis | **Gabungan beberapa metode** — skor berbobot untuk menilai kesesuaian lahan serta analisis tren dan perubahan antarwaktu untuk membandingkan hasil tahunan. |
| Uraian analisis singkat | Setiap sel mendapat skor dari ketinggian (35%), curah hujan (35%), dan tekstur tanah (30%). Skor gabungan menentukan kelas S1, S2, S3, atau N. DSS mengurutkan kabupaten/kota dari persentase S1 tertinggi. Penyebutnya adalah luas yang dianalisis di masing-masing daerah. |
| Indikator dinamis dan frekuensi | **Tahunan.** Masukannya adalah curah hujan tahunan (mm/tahun). Hasil yang dibandingkan adalah luas (ha) dan persentase tiap kelas kesesuaian. Persentase S1 menentukan prioritas daerah. |
| Sumber data dinamis | CHIRPS v2.0 Global Annual, Climate Hazards Center, University of California, Santa Barbara. [Halaman resmi CHIRPS](https://www.chc.ucsb.edu/data/chirps) |
| Periode awal | 2018. |
| Periode akhir | 2023 untuk data bawaan WebGIS. Tahun 2024 ditambahkan saat demo. |
| Jumlah periode | **6 periode tahunan** saat aplikasi pertama dibuka (2018–2023), menjadi **7 periode** setelah data demo 2024 dimasukkan. |
| Data yang diinput saat demo | Tahun **2024** dan CSV berisi **15 nilai rata-rata curah hujan tahunan**, satu nilai per kabupaten/kota. [Contoh CSV 2024](web/data/dinamis/contoh_input_2024.csv) |
| Teknologi WebGIS yang dipakai | HTML, CSS/Tailwind CSS, dan JavaScript untuk antarmuka, Leaflet 1.9.4 untuk peta interaktif, serta Chart.js 4.4.1 untuk grafik. Lapisan vektor memakai GeoJSON dan grid tahunan memakai JSON. Pengolahan geospasial menggunakan QGIS, Python, GDAL, Rasterio, dan NumPy. Server Python menyediakan layanan identifikasi titik pada raster 100 m. |

## Objek yang dihitung

Jumlah berikut dihitung dari fitur GeoJSON yang digunakan oleh lapisan WebGIS. Istilah *objek digitasi* pada tabel profil merujuk pada objek vektor yang tersedia. Proyek menggunakan batas administrasi dari data sekunder dan menghasilkan poligon kesesuaian melalui konversi raster. Jumlah objek yang digambar manual tidak terdokumentasi.

| Lapisan | Geometri | Jumlah fitur |
|---|---|---:|
| Batas kabupaten/kota | Poligon dan multipoligon | 15 |
| Pos hujan BMKG | Titik | 61 |
| Garis curah hujan (isohyet) | Garis | 114 |
| Zona curah hujan | Poligon | 108 |
| Kesesuaian lahan | Poligon | 755 |
| **Total** | | **1.053** |

Dari 755 poligon kesesuaian, **672** memiliki kelas kesesuaian dan **83** berkode *NoData* (belum dapat dinilai). Jumlah poligon menunjukkan banyaknya fitur, sedangkan peringkat DSS menggunakan **luas** wilayah dalam tiap kelas.

## Cara membaca hasil analisis

**Peta acuan 100 m** memakai rata-rata curah hujan 2021–2023. Untuk tampilan web, raster kelas hasil analisis diringkas menjadi sekitar 500 m, lalu dikonversi ke poligon. **Peta tahunan sekitar 1 km** memakai curah hujan tahun yang dipilih. Ketinggian dari Copernicus DEM GLO-30 dan tekstur tanah dari ISRIC SoilGrids tetap selama perbandingan tahunan.

| Kelas | Makna | Rentang skor berbobot |
|---|---|---|
| S1 | Sangat sesuai | Skor ≥ 3,25 |
| S2 | Cukup sesuai | 2,50 ≤ skor < 3,25 |
| S3 | Sesuai marjinal | 1,75 ≤ skor < 2,50 |
| N | Tidak sesuai | Skor < 1,75 |

Pada tab **Data dasar**, aktifkan **Tampilkan tekstur tanah di peta** untuk melihat kelas tekstur USDA pada kedalaman 0–30 cm. Legenda menunjukkan kelas yang terdapat pada grid analisis Lampung.

Pada tab **Prioritas**, daerah masuk **Prioritas 1** jika sedikitnya 50% luas yang dianalisis berada di kelas S1, **Prioritas 2** jika proporsi S1 mencapai 20% hingga kurang dari 50%, dan **Prioritas 3** jika kurang dari 20%. Jika dua daerah memiliki persentase S1 yang sama, DSS mendahulukan skor kesesuaian rata-rata yang lebih tinggi. Pilih angka pada kolom **Prioritas** untuk melihat persentase S2, perubahan dari periode sebelumnya, dan rekomendasi daerah.

## Demo penambahan tahun 2024

1. Buka tab **Tren & data**, lalu isi tahun **2024** pada bagian **Tambah data tahunan**.
2. Pilih **Unggah CSV** dan gunakan [contoh_input_2024.csv](web/data/dinamis/contoh_input_2024.csv). Kolom `kabupaten` berisi nama wilayah dan `curah_hujan_mm` berisi curah hujan dalam mm/tahun. Sebagai contoh, nilai Kota Bandar Lampung adalah **2.658 mm/tahun**.
3. Klik **Hitung dan tampilkan**. Bandingkan peta 2023 dan 2024, lalu buka tab **Prioritas** untuk melihat perubahan persentase S1 dan S2 per wilayah.

Untuk membentuk peta demo, aplikasi mengalikan rata-rata hujan 2018–2023 setiap sel dengan rasio antara nilai masukan 2024 dan rata-rata 2018–2023 kabupaten/kotanya. Dengan demikian, data hujan demo berasal dari CHIRPS 2024 yang diringkas per daerah, sedangkan pola di dalam daerah merupakan estimasi. Periode tambahan tersimpan di browser yang digunakan saat demo.
