"""Uji validasi CSV tanpa database. Jalankan: python test_integrasi.py"""
import integrasi as I

def baca(nama, jenis):
    return I.baca_csv(open("contoh_csv/" + nama, encoding="utf-8").read(), jenis)

def cek(label, hasil, harapan):
    assert hasil == harapan, (label, hasil, harapan)
    print("OK   ", label, "->", hasil)

b, g = baca("mahasiswa.csv", "mahasiswa"); v, g2 = I.validasi_mahasiswa(b)
cek("mahasiswa bersih: valid/galat", (len(v), len(g) + len(g2)), (5, 0))

b, g = baca("mahasiswa_ada_error.csv", "mahasiswa"); v, g2 = I.validasi_mahasiswa(b)
cek("mahasiswa error: valid/galat", (len(v), len(g2)), (1, 4))
for e in g2: print("      baris", e["baris"], "-", e["alasan"])

b, g = baca("jadwal.csv", "jadwal"); v, g2 = I.validasi_jadwal(b)
cek("jadwal valid/galat", (len(v), len(g2)), (3, 0))
cek("nama dosen ber-koma terbaca", v[0]["nama_dosen"], "Dosen Contoh, M.Kom")

b, g = baca("krs.csv", "krs"); v, g2 = I.validasi_krs(b)
cek("krs valid", (len(v), len(g2)), (6, 0))

b, g = I.baca_csv("nim;nama;prodi;uid_ktm\n1;A;TI;aa11\n", "mahasiswa")
cek("pemisah titik-koma (Excel)", len(b), 1)
b, g = I.baca_csv("nim,nama\n1,A\n", "mahasiswa")
cek("kolom kurang terdeteksi", g[0]["alasan"], "Kolom wajib tidak ada: prodi, uid_ktm")
b, g = I.baca_csv("kode_mk,nama_mk,nidn,nama_dosen,hari,jam_mulai,jam_selesai,ruangan\nX,Y,1,Z,Senin,10:00,09:00,R\nX,Y,1,Z,Hari,08:00,09:00,R\nX,Y,1,Z,Senin,8,9,R\n", "jadwal")
v, g2 = I.validasi_jadwal(b)
cek("jadwal salah: valid/galat", (len(v), len(g2)), (0, 3))
print("\nSemua uji lolos.")
