# Panduan Setup Database MySQL di VPS (WebGIS Kopi Lampung)

File SQL yang perlu diimpor: **`database/kopi_lampung_mysql.sql`**

---

## 1. Install driver Python MySQL di VPS
`kopi-webgis.service` berjalan menggunakan `/usr/bin/python3`. Install paket `python3-pymysql`:

```bash
sudo apt update
sudo apt install -y python3-pymysql
```

Verifikasi:
```bash
/usr/bin/python3 -c "import pymysql; print(pymysql.__version__)"
```

---

## 2. Impor file SQL & buat user aplikasi MySQL

```bash
sudo mysql < database/kopi_lampung_mysql.sql
```

Lalu buat user khusus aplikasi (ganti `PASSWORD_KUAT_DISINI`):

```sql
CREATE USER IF NOT EXISTS 'kopi_app'@'localhost' IDENTIFIED BY 'PASSWORD_KUAT_DISINI';
CREATE USER IF NOT EXISTS 'kopi_app'@'127.0.0.1' IDENTIFIED BY 'PASSWORD_KUAT_DISINI';
GRANT SELECT, INSERT, UPDATE, DELETE ON kopi_lampung.* TO 'kopi_app'@'localhost';
GRANT SELECT, INSERT, UPDATE, DELETE ON kopi_lampung.* TO 'kopi_app'@'127.0.0.1';
FLUSH PRIVILEGES;
```

---

## 3. Pasang konfigurasi environment di `/etc/kopi-webgis.env`

`web/server.py` otomatis membaca `/etc/kopi-webgis.env` saat dijalankan (atau bisa juga lewat `EnvironmentFile=/etc/kopi-webgis.env` di `kopi-webgis.service`).

```bash
sudo tee /etc/kopi-webgis.env > /dev/null <<'EOF'
MYSQL_HOST=127.0.0.1
MYSQL_PORT=3306
MYSQL_DATABASE=kopi_lampung
MYSQL_USER=kopi_app
MYSQL_PASSWORD=PASSWORD_KUAT_DISINI
EOF

sudo chmod 640 /etc/kopi-webgis.env
# Sesuaikan grup dengan user yang menjalankan kopi-webgis.service (misal ubuntu atau www-data)
sudo chown root:ubuntu /etc/kopi-webgis.env
```

---

## 4. Pastikan Nginx mem-proxy seluruh `/api/`

Pastikan blok `location` di konfigurasi Nginx meneruskan seluruh `/api/` (bukan hanya `/api/identify`) ke `127.0.0.1:8085`:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:8085;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
}
```

Jika mengubah konfigurasi Nginx:
```bash
sudo nginx -t && sudo systemctl reload nginx
```

---

## 5. Restart layanan & verifikasi

```bash
sudo systemctl restart kopi-webgis.service
curl -s http://127.0.0.1:8085/api/health
```

Hasil yang diharapkan:
```json
{"ok": true, "gdal_ready": true, "mysql_driver": "pymysql", "mysql_configured": true, "mysql_connected": true, "storage": "mysql", "detail": "OK"}
```

Cek endpoint periode:
```bash
curl -s http://127.0.0.1:8085/api/periods
```

Hasil yang diharapkan:
```json
{"ok": true, "storage": "mysql", "periods": []}
```

Setelah itu, buka WebGIS di browser → tab **Tren & data** → keterangan di bawah form akan otomatis berubah menjadi **"Data tambahan tersimpan permanen di database MySQL server."** dan setiap upload CSV / input tabel / skenario akan langsung tersimpan di MySQL.
