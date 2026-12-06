"""Uji logika inti tanpa database. Jalankan: python test_logika.py"""
from datetime import datetime, time
import logika as L

MULAI, SELESAI = time(8, 0), time(10, 30)
SENIN = lambda jam, mnt: datetime(2026, 12, 7, jam, mnt)   # 7 Des 2026 = Senin

def cek(nama, hasil, harapan):
    ok = hasil == harapan
    print(("OK   " if ok else "GAGAL"), nama, "->", hasil)
    assert ok

cek("hari 7 Des 2026", L.nama_hari(SENIN(8, 0)), "Senin")
cek("tap 07:49 (terlalu awal)", L.jadwal_sedang_aktif(SENIN(7, 49), "Senin", MULAI, SELESAI), False)
cek("tap 07:50 (jendela awal)", L.jadwal_sedang_aktif(SENIN(7, 50), "Senin", MULAI, SELESAI), True)
cek("tap 10:30 (batas akhir)", L.jadwal_sedang_aktif(SENIN(10, 30), "Senin", MULAI, SELESAI), True)
cek("tap 10:31 (kelas bubar)", L.jadwal_sedang_aktif(SENIN(10, 31), "Senin", MULAI, SELESAI), False)
cek("hari salah", L.jadwal_sedang_aktif(datetime(2026, 12, 8, 8, 30), "Senin", MULAI, SELESAI), False)
cek("status 08:15 (batas toleransi)", L.tentukan_status(SENIN(8, 15), MULAI), "hadir")
cek("status 08:16", L.tentukan_status(SENIN(8, 16), MULAI), "terlambat")
cek("persentase 10/14", L.hitung_persentase(10, 14), 71.4)
cek("peringatan 71.4%", L.perlu_peringatan_dini(71.4), True)
cek("peringatan 75%", L.perlu_peringatan_dini(75.0), False)
cek("belum ada pertemuan", L.hitung_persentase(0, 0), 100.0)
print("\nSemua uji lolos.")
