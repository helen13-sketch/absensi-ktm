"""Mengisi data contoh (dummy). Jalankan sekali: python seed.py"""
from datetime import time
from app import create_app
from models import db, Dosen, MataKuliah, Jadwal, Mahasiswa, KRS

app = create_app()
with app.app_context():
    db.drop_all()
    db.create_all()

    dosen = Dosen(nidn="0101010101", nama="Dosen Contoh, M.Kom")
    db.session.add(dosen)
    db.session.flush()

    ais = MataKuliah(kode="TI301", nama="Arsitektur Intelligence System", dosen_id=dosen.id)
    basdat = MataKuliah(kode="TI302", nama="Basis Data", dosen_id=dosen.id)
    db.session.add_all([ais, basdat])
    db.session.flush()

    db.session.add_all([
        Jadwal(mata_kuliah_id=ais.id, hari="Senin", jam_mulai=time(8, 0), jam_selesai=time(10, 30), ruangan="R101"),
        Jadwal(mata_kuliah_id=basdat.id, hari="Selasa", jam_mulai=time(13, 0), jam_selesai=time(15, 30), ruangan="Lab 1"),
    ])

    mahasiswa = [
        Mahasiswa(nim="2403040001", nama="Mahasiswa Contoh 1", prodi="Teknologi Informasi", uid_ktm="04A1B2C3"),
        Mahasiswa(nim="2403040002", nama="Mahasiswa Contoh 2", prodi="Teknologi Informasi", uid_ktm="04D4E5F6"),
        Mahasiswa(nim="2403040003", nama="Mahasiswa Contoh 3", prodi="Teknologi Informasi", uid_ktm="04070809"),
    ]
    db.session.add_all(mahasiswa)
    db.session.flush()

    for m in mahasiswa:
        db.session.add_all([KRS(mahasiswa_id=m.id, mata_kuliah_id=ais.id),
                            KRS(mahasiswa_id=m.id, mata_kuliah_id=basdat.id)])
    db.session.commit()
    print("Data contoh berhasil dibuat.")
