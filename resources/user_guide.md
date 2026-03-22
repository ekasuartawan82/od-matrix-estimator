# PANDUAN PENGGUNA 📘
**Aplikasi Estimasi Matriks OD untuk Analisis Dampak Lalu Lintas (Andalalin)**
**Versi:** 1.0  
**Tanggal:** Desember 2025  
**Penulis:** Putu Eka Suartawan

## 📑 DAFTAR ISI
1.  [Pengantar](#pengantar)
2.  [Instalasi dan Aktivasi](#instalasi)
3.  [Konsep Dasar](#konsep-dasar)
4.  [Panduan Langkah-demi-Langkah](#panduan)
5.  [Interpretasi Hasil](#interpretasi)
6.  [Troubleshooting](#troubleshooting)
7.  [Batasan dan Keterbatasan](#batasan)
8.  [Kontak dan Dukungan](#kontak)

---

## 1. PENGANTAR {#pengantar}

### 1.1 Tentang Aplikasi
Aplikasi ini dikembangkan sebagai bagian dari riset doktoral di bidang rekayasa lalu lintas untuk mengatasi masalah kualitas estimasi Matriks Asal-Tujuan (OD) dalam dokumen Analisis Dampak Lalu Lintas (Andalalin) di Indonesia.

**Masalah yang Diselesaikan:**
*   Estimasi matriks OD sering tidak tervalidasi dengan traffic counts lapangan.
*   Parameter fungsi hambatan (β) di-copy tanpa kalibrasi untuk kondisi lokal.
*   Tidak ada prosedur updating sistematis dengan data traffic counts.
*   Validasi menggunakan metrik yang tidak tepat (percentage error vs GEH statistic).

**Solusi yang Ditawarkan:**
*   Kalibrasi sistematis parameter β menggunakan data traffic counts lokal.
*   Maximum Entropy updating untuk improve fit terhadap observed volumes.
*   Validasi menggunakan standar UK TAG (GEH < 5 untuk ≥85% links).
*   Workflow terintegrasi: Calibration → Assignment → Validation → Updating → Export.

### 1.2 Mode Lisensi
Fitur ini memiliki dua mode operasi:

**MODE TRIAL (Tanpa Lisensi)**
*   ✅ Gratis tanpa batasan waktu
*   ✅ Semua fitur tersedia penuh
*   ⚠️ **BATASAN:** Maksimal 5 zona per proyek
*   ⚠️ Watermark "TRIAL VERSION" di export Excel/PDF
*   🎯 Cocok untuk: Pembelajaran, testing metodologi, proyek kecil

**MODE LICENSED (Dengan Kode Aktivasi)**
*   ✅ Unlimited zones (tested sampai 50 zona)
*   ✅ No watermark di semua export
*   ✅ Priority support via email/WhatsApp
*   ✅ Akses ke update aplikasi
*   🎯 Cocok untuk: Submission andalalin profesional, proyek skala besar

**Cara Mendapatkan Lisensi:**
Hubungi: putu.eka@poltradabali.ac.id dengan subject "License Request OD Matrix App".

---

## 2. INSTALASI DAN AKTIVASI {#instalasi}

### 2.1 Persyaratan Sistem
**Minimum:** Windows 10 (64-bit), 4 GB RAM, Intel Core i3.  
**Recommended:** Windows 11 (64-bit), 8 GB RAM, Intel Core i5.

### 2.2 Instalasi
1.  Download installer `ODMatrixEstimator_Setup_v1.0.exe`.
2.  Double-click installer → Follow wizard.
3.  Install di `C:\Program Files\ODMatrixEstimator\` (default).
4.  Klik Finish → Aplikasi akan launch otomatis.

### 2.3 Aktivasi Lisensi (Opsional)
Buka menu **Help → Enter License Key**, paste key (format: `ODME-XXXX-XXXX-XXXX-XXXX`), klik Activate, lalu Restart aplikasi. 
Jika tidak punya key, aplikasi berjalan dalam Trial Mode.

---

## 3. KONSEP DASAR {#konsep-dasar}

### 3.1 Apa itu Matriks OD?
Tabel dua dimensi yang merepresentasikan pola pergerakan kendaraan antar zona.
Sel (i,j) adalah jumlah perjalanan dari Zona i ke Zona j. Model ini mengabaikan trips intrazonal (diagonal = 0).

### 3.2 Workflow Umum
1.  **INPUT DATA:** Zonasi, Bangkitan/Tarikan, Jarak, Counts.
2.  **KALIBRASI PARAMETER β:** Mencari impedansi optimal.
3.  **GENERATE PRIOR MATRIX:** Gravity Model (Doubly-constrained).
4.  **VALIDASI INITIAL:** Cek GEH, RMSE, R².
5.  **UPDATING (MaxEnt):** Optimasi matriks dengan traffic counts.
6.  **EXPORT RESULTS:** Laporan Excel/CSV/PDF.

---

## 4. PANDUAN LANGKAH-DEMI-LANGKAH {#panduan}

### 4.1 Membuat Proyek Baru
**File → New Project**. Isi Nama, Lokasi, Tahun, dan Tipe Proyek.

### 4.2 Mendefinisikan Zona
**Tab Zones → Add Zone**. Input ID, Name, Centroid (X,Y), Production, Attraction.
Klik **Validate Zones** untuk cek balancing (Wajib balanced).

### 4.3 Input Network Data
**Tab Network → Import Network**. Bisa dari Shapefile, Excel Template, atau Manual.
Pastikan setiap zona terhubung ke centroid node (`is_centroid=True`).

### 4.4 Input Distance/Time Matrix
**Tab Impedance**. Hitung otomatis dari network ("Calculate from Network") atau import matrix eksternal.

### 4.5 Input Traffic Counts
**Tab Traffic Counts → Add Count**. Pilih Link ID, input volume, direction.
Minimal 1 count per zona disarankan.

### 4.6 Kalibrasi Parameter β
**Tab Calibration → Run Calibration**.
Aplikasi akan mentest range β (0.01 - 0.30) dan mencari RMSE terendah.
Review kurva kalibrasi (harus U-shaped). Accept jika optimal.

### 4.7 Generate Prior OD Matrix
**Tab Matrix Estimation → Generate Prior Matrix**.
Gunakan β hasil kalibrasi. Check heatmap untuk sanity check.

### 4.8 Initial Validation
**Section Validation → Run Assignment**.
Lihat GEH Pass Rate. Jika < 85%, perlu Updating.

### 4.9 Maximum Entropy Updating
**Section Updating → Configure Update**.
Set Max Iterations (100-500) dan Target (GEH >= 85%).
**Run Updating**. Algoritma akan iterative memperbaiki matriks agar fit dengan counts.
Pastikan metrics improve (RMSE turun, R² naik, GEH naik).

### 4.10 Export Results
**Tab Export**. Pilih Excel (lengkap), CSV, atau PDF Report.

---

## 5. INTERPRETASI HASIL {#interpretasi}

### 5.1 Validation Metrics
*   **GEH (Geoffrey E. Havers):** Standar utama. Target: GEH < 5 pada >85% link.
*   **RMSE:** Root Mean Square Error. Error absolut rata-rata. Bandingkan dengan mean volume (%RMSE < 30% bagus).
*   **R²:** Kecocokan pola (0-1). Untuk OD matriks, R² > 0.5 cukup baik, > 0.8 sangat baik.

### 5.2 Quality Tier
Aplikasi memberi rating otomatis:
*   ⭐⭐⭐⭐⭐ **Tier 1 (Excellent):** GEH ≥ 90%, R² ≥ 0.90.
*   ⭐⭐⭐⭐ **Tier 2 (Good):** GEH ≥ 85%, R² ≥ 0.85.
*   ⭐⭐⭐ **Tier 3 (Acceptable):** GEH ≥ 75%.
*   ⭐ **Tier 4 (Poor):** Perlu kalibrasi ulang/cek data.

---

## 6. TROUBLESHOOTING {#troubleshooting}

*   **Zone X has no centroid:** Set node flag `is_centroid` di Network Editor.
*   **Network Disconnected:** Tambah link penghubung antar zona terisolasi.
*   **Calibration Curve Flat:** Data counts mungkin tidak sensitif atau salah lokasi. Tambah counts.
*   **Max Iterations Reached:** Naikkan limit iterasi atau turunkan learning rate jika osilasi.
*   **Negative R²:** Model awal sangat buruk. Cek satuan cost matrix (mungkin pakai meter padahal speed km/h?).

---

## 7. BATASAN {#batasan}

*   **Trial Mode:** Max 5 zona.
*   **Intrazonal:** Diasumsikan 0. Jangan buat zona terlalu besar (> 2-5km).
*   **Static Assignment:** All-or-Nothing (tidak memodelkan kemacetan/rerouting).

---

## 8. KONTAK {#kontak}

**License Requests:** putu.eka@poltradabali.ac.id
**Support:** WhatsApp (081236431941)
**Bug Reports:** GitHub Issues

**Citation:**
Suartawan, E. (2025). *OD Matrix Estimator: A Maximum Entropy Approach for Traffic Impact Assessment in Indonesia*. Doctoral Dissertation, Udayana University.

---
**END OF USER GUIDE**
