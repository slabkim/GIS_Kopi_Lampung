-- ============================================================================
-- Database MySQL: WebGIS Kesesuaian Lahan Kopi Robusta Provinsi Lampung
-- Kompatibel dengan: MySQL 8.0+ dan MariaDB 10.5+
-- Cara impor di VPS:
--   mysql -u root -p < database/kopi_lampung_mysql.sql
-- (Jika ingin memakai nama database lain, ubah/hapus baris CREATE DATABASE & USE)
-- ============================================================================

CREATE DATABASE IF NOT EXISTS `kopi_lampung`
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `kopi_lampung`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ----------------------------------------------------------------------------
-- 1. Master 15 Kabupaten/Kota di Provinsi Lampung
--    Urutan id (1..15) sama persis dengan indeks kab_names di grid_kopi.json
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `kabupaten` (
  `id` TINYINT UNSIGNED NOT NULL,
  `nama` VARCHAR(100) NOT NULL,
  `luas_ha` DECIMAL(12,2) DEFAULT NULL,
  `rata_elevasi_mdpl` DECIMAL(8,2) DEFAULT NULL,
  `tekstur_dominan` VARCHAR(50) DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_kabupaten_nama` (`nama`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 2. Periode Analisis Tahunan (Baseline CHIRPS 2018-2023 + Input Pengguna)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `periode_analisis` (
  `tahun` SMALLINT UNSIGNED NOT NULL,
  `tipe` ENUM('baseline', 'input') NOT NULL DEFAULT 'input',
  `metode` ENUM('chirps', 'kabupaten', 'skenario') NOT NULL DEFAULT 'kabupaten',
  `sumber` VARCHAR(150) NOT NULL,
  `persen_skenario` DECIMAL(6,2) DEFAULT NULL,
  `ch_rata_provinsi_mm` DECIMAL(8,2) DEFAULT NULL,
  `s1_ha` DECIMAL(12,2) DEFAULT NULL,
  `s1_pct` DECIMAL(6,2) DEFAULT NULL,
  `s2_ha` DECIMAL(12,2) DEFAULT NULL,
  `s2_pct` DECIMAL(6,2) DEFAULT NULL,
  `s3_ha` DECIMAL(12,2) DEFAULT NULL,
  `s3_pct` DECIMAL(6,2) DEFAULT NULL,
  `n_ha` DECIMAL(12,2) DEFAULT NULL,
  `n_pct` DECIMAL(6,2) DEFAULT NULL,
  `skor_rata` DECIMAL(5,3) DEFAULT NULL,
  `created_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`tahun`),
  KEY `idx_periode_tipe` (`tipe`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 3. Detail Curah Hujan & Rekap Kesesuaian per Kabupaten per Tahun
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `curah_hujan_kabupaten` (
  `id` INT UNSIGNED NOT NULL AUTO_INCREMENT,
  `tahun` SMALLINT UNSIGNED NOT NULL,
  `kabupaten_id` TINYINT UNSIGNED NOT NULL,
  `curah_hujan_mm` DECIMAL(8,2) NOT NULL,
  `s1_ha` DECIMAL(12,2) DEFAULT NULL,
  `s1_pct` DECIMAL(6,2) DEFAULT NULL,
  `s2_ha` DECIMAL(12,2) DEFAULT NULL,
  `s2_pct` DECIMAL(6,2) DEFAULT NULL,
  `s3_ha` DECIMAL(12,2) DEFAULT NULL,
  `s3_pct` DECIMAL(6,2) DEFAULT NULL,
  `n_ha` DECIMAL(12,2) DEFAULT NULL,
  `n_pct` DECIMAL(6,2) DEFAULT NULL,
  `skor_rata` DECIMAL(5,3) DEFAULT NULL,
  `updated_at` TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_ch_tahun_kab` (`tahun`, `kabupaten_id`),
  KEY `idx_ch_kabupaten` (`kabupaten_id`),
  CONSTRAINT `fk_ch_periode` FOREIGN KEY (`tahun`) REFERENCES `periode_analisis` (`tahun`) ON DELETE CASCADE,
  CONSTRAINT `fk_ch_kabupaten` FOREIGN KEY (`kabupaten_id`) REFERENCES `kabupaten` (`id`) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 4. Rekap Peta Acuan 100 m (Rata-rata CHIRPS 2021-2023)
-- ----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS `rekap_acuan_100m` (
  `kabupaten_id` TINYINT UNSIGNED NOT NULL,
  `total_ha` DECIMAL(12,2) NOT NULL,
  `total_km2` DECIMAL(10,2) NOT NULL,
  `s1_ha` DECIMAL(12,2) NOT NULL,
  `s1_pct` DECIMAL(6,2) NOT NULL,
  `s2_ha` DECIMAL(12,2) NOT NULL,
  `s2_pct` DECIMAL(6,2) NOT NULL,
  `s3_ha` DECIMAL(12,2) NOT NULL,
  `s3_pct` DECIMAL(6,2) NOT NULL,
  `n_ha` DECIMAL(12,2) NOT NULL,
  `n_pct` DECIMAL(6,2) NOT NULL,
  `mean_score` DECIMAL(5,2) NOT NULL,
  `mean_elev_mdpl` DECIMAL(8,2) NOT NULL,
  `mean_rain_mm` DECIMAL(8,2) NOT NULL,
  `dominant_texture` VARCHAR(50) NOT NULL,
  PRIMARY KEY (`kabupaten_id`),
  CONSTRAINT `fk_acuan_kabupaten` FOREIGN KEY (`kabupaten_id`) REFERENCES `kabupaten` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ----------------------------------------------------------------------------
-- 5. View Ringkasan Gabungan per Periode & Kabupaten
-- ----------------------------------------------------------------------------
CREATE OR REPLACE VIEW `v_rekap_periode_kabupaten` AS
SELECT
  p.tahun,
  p.tipe,
  p.metode,
  p.sumber,
  k.id AS kabupaten_id,
  k.nama AS kabupaten,
  c.curah_hujan_mm,
  c.s1_ha,
  c.s1_pct,
  c.s2_ha,
  c.s2_pct,
  c.s3_ha,
  c.s3_pct,
  c.n_ha,
  c.n_pct,
  c.skor_rata,
  p.updated_at
FROM `periode_analisis` p
JOIN `curah_hujan_kabupaten` c ON c.tahun = p.tahun
JOIN `kabupaten` k ON k.id = c.kabupaten_id
ORDER BY p.tahun ASC, k.id ASC;

SET FOREIGN_KEY_CHECKS = 1;

-- ============================================================================
-- DATA AWAL (SEED)
-- ============================================================================

-- Seed Master Kabupaten (15 wilayah)
INSERT INTO `kabupaten` (`id`, `nama`, `luas_ha`, `rata_elevasi_mdpl`, `tekstur_dominan`) VALUES
  (1, 'Kota Bandar Lampung', 10503.00, 179.90, 'Clay Loam'),
  (2, 'Kota Metro', 4888.00, 50.70, 'Clay'),
  (3, 'Kabupaten Lampung Barat', 204905.00, 884.10, 'Clay'),
  (4, 'Kabupaten Lampung Tengah', 449734.00, 66.00, 'Clay'),
  (5, 'Kabupaten Lampung Timur', 368267.00, 35.00, 'Clay Loam'),
  (6, 'Kabupaten Lampung Utara', 263853.00, 164.00, 'Clay'),
  (7, 'Kabupaten Mesuji', 200633.00, 17.20, 'Clay'),
  (8, 'Kabupaten Pesawaran', 122108.00, 272.90, 'Clay'),
  (9, 'Kabupaten Pesisir Barat', 275791.00, 345.70, 'Clay Loam'),
  (10, 'Kabupaten Pringsewu', 60723.00, 181.00, 'Clay'),
  (11, 'Kabupaten Way Kanan', 344058.00, 137.20, 'Clay'),
  (12, 'Kabupaten Tanggamus', 276162.00, 466.10, 'Clay'),
  (13, 'Kabupaten Tulang Bawang', 291428.00, 15.60, 'Clay'),
  (14, 'Kabupaten Tulang Bawang Barat', 123791.00, 32.50, 'Clay'),
  (15, 'Kabupaten Lampung Selatan', 205011.00, 80.20, 'Clay')
ON DUPLICATE KEY UPDATE
  `nama` = VALUES(`nama`),
  `luas_ha` = VALUES(`luas_ha`),
  `rata_elevasi_mdpl` = VALUES(`rata_elevasi_mdpl`),
  `tekstur_dominan` = VALUES(`tekstur_dominan`);

-- Seed Rekap Peta Acuan 100 m
INSERT INTO `rekap_acuan_100m` (`kabupaten_id`, `total_ha`, `total_km2`, `s1_ha`, `s1_pct`, `s2_ha`, `s2_pct`, `s3_ha`, `s3_pct`, `n_ha`, `n_pct`, `mean_score`, `mean_elev_mdpl`, `mean_rain_mm`, `dominant_texture`) VALUES
  (1, 10503.00, 105.00, 1532.00, 14.59, 8833.00, 84.10, 138.00, 1.31, 0.00, 0.00, 2.92, 179.90, 2598.50, 'Clay Loam'),
  (2, 4888.00, 48.90, 0.00, 0.00, 72.00, 1.47, 4816.00, 98.53, 0.00, 0.00, 2.35, 50.70, 2774.40, 'Clay'),
  (3, 204905.00, 2049.00, 0.00, 0.00, 89775.00, 43.81, 111065.00, 54.20, 4065.00, 1.98, 2.44, 884.10, 3241.80, 'Clay'),
  (4, 449734.00, 4497.30, 371.00, 0.08, 53589.00, 11.92, 395774.00, 88.00, 0.00, 0.00, 2.34, 66.00, 2936.00, 'Clay'),
  (5, 368267.00, 3682.70, 0.00, 0.00, 157808.00, 42.85, 210459.00, 57.15, 0.00, 0.00, 2.47, 35.00, 2835.90, 'Clay Loam'),
  (6, 263853.00, 2638.50, 6642.00, 2.52, 52718.00, 19.98, 203513.00, 77.13, 980.00, 0.37, 2.28, 164.00, 3006.30, 'Clay'),
  (7, 200633.00, 2006.30, 0.00, 0.00, 3995.00, 1.99, 196638.00, 98.01, 0.00, 0.00, 2.26, 17.20, 2963.70, 'Clay'),
  (8, 122108.00, 1221.10, 14604.00, 11.96, 72248.00, 59.17, 34730.00, 28.44, 526.00, 0.43, 2.75, 272.90, 2739.90, 'Clay'),
  (9, 275791.00, 2757.90, 0.00, 0.00, 149991.00, 54.39, 121231.00, 43.96, 4569.00, 1.66, 2.51, 345.70, 3254.60, 'Clay Loam'),
  (10, 60723.00, 607.20, 1956.00, 3.22, 51575.00, 84.93, 7192.00, 11.84, 0.00, 0.00, 2.75, 181.00, 2790.50, 'Clay'),
  (11, 344058.00, 3440.60, 81.00, 0.02, 92632.00, 26.92, 250546.00, 72.82, 799.00, 0.23, 2.31, 137.20, 3010.90, 'Clay'),
  (12, 276162.00, 2761.60, 7836.00, 2.84, 187555.00, 67.91, 74439.00, 26.95, 6332.00, 2.29, 2.65, 466.10, 3105.40, 'Clay'),
  (13, 291428.00, 2914.30, 0.00, 0.00, 10923.00, 3.75, 280505.00, 96.25, 0.00, 0.00, 2.18, 15.60, 3029.40, 'Clay'),
  (14, 123791.00, 1237.90, 0.00, 0.00, 0.00, 0.00, 123791.00, 100.00, 0.00, 0.00, 2.05, 32.50, 3078.70, 'Clay'),
  (15, 205011.00, 2050.10, 3409.00, 1.66, 85410.00, 41.66, 116192.00, 56.68, 0.00, 0.00, 2.54, 80.20, 2587.90, 'Clay')
ON DUPLICATE KEY UPDATE
  `total_ha` = VALUES(`total_ha`), `total_km2` = VALUES(`total_km2`),
  `s1_ha` = VALUES(`s1_ha`), `s1_pct` = VALUES(`s1_pct`),
  `s2_ha` = VALUES(`s2_ha`), `s2_pct` = VALUES(`s2_pct`),
  `s3_ha` = VALUES(`s3_ha`), `s3_pct` = VALUES(`s3_pct`),
  `n_ha` = VALUES(`n_ha`), `n_pct` = VALUES(`n_pct`),
  `mean_score` = VALUES(`mean_score`), `mean_elev_mdpl` = VALUES(`mean_elev_mdpl`),
  `mean_rain_mm` = VALUES(`mean_rain_mm`), `dominant_texture` = VALUES(`dominant_texture`);

-- Seed Periode Baseline CHIRPS (2018-2023)
-- Catatan: Tahun 2024 tidak di-seed agar bisa langsung ditambahkan dari WebGIS (Upload CSV / Tabel / Skenario).
INSERT INTO `periode_analisis` (`tahun`, `tipe`, `metode`, `sumber`, `persen_skenario`, `ch_rata_provinsi_mm`, `s1_ha`, `s1_pct`, `s2_ha`, `s2_pct`, `s3_ha`, `s3_pct`, `n_ha`, `n_pct`, `skor_rata`) VALUES
  (2018, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 2484.80, 318056.00, 9.43, 1881187.00, 55.77, 1173845.00, 34.80, 123.00, 0.00, 2.721),
  (2019, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 1969.20, 602663.00, 17.87, 2757094.00, 81.73, 13454.00, 0.40, 0.00, 0.00, 2.925),
  (2020, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 3195.70, 2963.00, 0.09, 617394.00, 18.30, 2706826.00, 80.24, 46029.00, 1.36, 2.244),
  (2021, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 3080.10, 16905.00, 0.50, 867501.00, 25.72, 2462889.00, 73.01, 25917.00, 0.77, 2.342),
  (2022, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 3548.70, 0.00, 0.00, 373943.00, 11.09, 1858616.00, 55.10, 1140652.00, 33.82, 2.040),
  (2023, 'baseline', 'chirps', 'CHIRPS v2.0', NULL, 2305.10, 527989.00, 15.65, 2729881.00, 80.93, 115342.00, 3.42, 0.00, 0.00, 2.888)
ON DUPLICATE KEY UPDATE
  `ch_rata_provinsi_mm` = VALUES(`ch_rata_provinsi_mm`),
  `s1_ha` = VALUES(`s1_ha`), `s1_pct` = VALUES(`s1_pct`),
  `s2_ha` = VALUES(`s2_ha`), `s2_pct` = VALUES(`s2_pct`),
  `s3_ha` = VALUES(`s3_ha`), `s3_pct` = VALUES(`s3_pct`),
  `n_ha` = VALUES(`n_ha`), `n_pct` = VALUES(`n_pct`),
  `skor_rata` = VALUES(`skor_rata`);

-- Seed Curah Hujan Baseline per Kabupaten (2018-2023, 90 baris)
INSERT INTO `curah_hujan_kabupaten` (`tahun`, `kabupaten_id`, `curah_hujan_mm`) VALUES
  (2018, 1, 2018.30),
  (2018, 2, 2303.30),
  (2018, 3, 2696.90),
  (2018, 4, 2483.30),
  (2018, 5, 2236.60),
  (2018, 6, 2595.80),
  (2018, 7, 2556.60),
  (2018, 8, 2191.50),
  (2018, 9, 2677.00),
  (2018, 10, 2236.40),
  (2018, 11, 2626.90),
  (2018, 12, 2539.70),
  (2018, 13, 2567.10),
  (2018, 14, 2666.60),
  (2018, 15, 2017.90),
  (2019, 1, 1743.20),
  (2019, 2, 1907.60),
  (2019, 3, 2070.80),
  (2019, 4, 1970.50),
  (2019, 5, 1908.50),
  (2019, 6, 1987.30),
  (2019, 7, 2031.10),
  (2019, 8, 1850.80),
  (2019, 9, 1976.80),
  (2019, 10, 1933.40),
  (2019, 11, 2045.70),
  (2019, 12, 1987.90),
  (2019, 13, 2001.30),
  (2019, 14, 2082.30),
  (2019, 15, 1723.00),
  (2020, 1, 2981.20),
  (2020, 2, 3137.80),
  (2020, 3, 3350.90),
  (2020, 4, 3185.60),
  (2020, 5, 3165.00),
  (2020, 6, 3136.90),
  (2020, 7, 3042.20),
  (2020, 8, 3204.60),
  (2020, 9, 3533.70),
  (2020, 10, 3189.60),
  (2020, 11, 3012.40),
  (2020, 12, 3481.70),
  (2020, 13, 3120.10),
  (2020, 14, 3082.40),
  (2020, 15, 2990.90),
  (2021, 1, 2750.10),
  (2021, 2, 2929.00),
  (2021, 3, 3300.70),
  (2021, 4, 3028.80),
  (2021, 5, 3038.00),
  (2021, 6, 3018.50),
  (2021, 7, 2926.30),
  (2021, 8, 2920.90),
  (2021, 9, 3409.20),
  (2021, 10, 2934.00),
  (2021, 11, 3033.00),
  (2021, 12, 3227.10),
  (2021, 13, 3103.00),
  (2021, 14, 3141.00),
  (2021, 15, 2813.20),
  (2022, 1, 2999.50),
  (2022, 2, 3163.10),
  (2022, 3, 3967.50),
  (2022, 4, 3397.70),
  (2022, 5, 3194.80),
  (2022, 6, 3605.60),
  (2022, 7, 3699.90),
  (2022, 8, 3182.80),
  (2022, 9, 4021.70),
  (2022, 10, 3234.10),
  (2022, 11, 3675.90),
  (2022, 12, 3681.00),
  (2022, 13, 3619.70),
  (2022, 14, 3745.40),
  (2022, 15, 2990.10),
  (2023, 1, 1934.20),
  (2023, 2, 2193.20),
  (2023, 3, 2465.50),
  (2023, 4, 2382.20),
  (2023, 5, 2272.90),
  (2023, 6, 2390.80),
  (2023, 7, 2276.90),
  (2023, 8, 2098.00),
  (2023, 9, 2322.30),
  (2023, 10, 2192.20),
  (2023, 11, 2315.90),
  (2023, 12, 2359.10),
  (2023, 13, 2349.10),
  (2023, 14, 2348.30),
  (2023, 15, 1958.40)
ON DUPLICATE KEY UPDATE
  `curah_hujan_mm` = VALUES(`curah_hujan_mm`);
