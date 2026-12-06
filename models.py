"""Definisi tabel (sesuai ERD): dosen, mata_kuliah, jadwal, mahasiswa, krs, presensi."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Dosen(db.Model):
    __tablename__ = "dosen"
    id = db.Column(db.Integer, primary_key=True)
    nidn = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)

    mata_kuliah = db.relationship("MataKuliah", back_populates="dosen")


class MataKuliah(db.Model):
    __tablename__ = "mata_kuliah"
    id = db.Column(db.Integer, primary_key=True)
    kode = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)
    dosen_id = db.Column(db.Integer, db.ForeignKey("dosen.id"), nullable=False)

    dosen = db.relationship("Dosen", back_populates="mata_kuliah")
    jadwal = db.relationship("Jadwal", back_populates="mata_kuliah")


class Jadwal(db.Model):
    __tablename__ = "jadwal"
    id = db.Column(db.Integer, primary_key=True)
    mata_kuliah_id = db.Column(db.Integer, db.ForeignKey("mata_kuliah.id"), nullable=False)
    hari = db.Column(db.String(10), nullable=False)      # Senin..Minggu
    jam_mulai = db.Column(db.Time, nullable=False)
    jam_selesai = db.Column(db.Time, nullable=False)
    ruangan = db.Column(db.String(30))

    mata_kuliah = db.relationship("MataKuliah", back_populates="jadwal")


class Mahasiswa(db.Model):
    __tablename__ = "mahasiswa"
    id = db.Column(db.Integer, primary_key=True)
    nim = db.Column(db.String(20), unique=True, nullable=False)
    nama = db.Column(db.String(100), nullable=False)
    prodi = db.Column(db.String(60))
    # Master Data NIM-UID KTM (Single Source of Truth): satu NIM, satu UID unik
    uid_ktm = db.Column(db.String(32), unique=True, nullable=False)


class KRS(db.Model):
    """Mahasiswa mengambil mata kuliah apa (relasi many-to-many)."""
    __tablename__ = "krs"
    id = db.Column(db.Integer, primary_key=True)
    mahasiswa_id = db.Column(db.Integer, db.ForeignKey("mahasiswa.id"), nullable=False)
    mata_kuliah_id = db.Column(db.Integer, db.ForeignKey("mata_kuliah.id"), nullable=False)

    __table_args__ = (db.UniqueConstraint("mahasiswa_id", "mata_kuliah_id", name="uq_krs"),)


class Presensi(db.Model):
    __tablename__ = "presensi"
    id = db.Column(db.Integer, primary_key=True)
    mahasiswa_id = db.Column(db.Integer, db.ForeignKey("mahasiswa.id"), nullable=False)
    jadwal_id = db.Column(db.Integer, db.ForeignKey("jadwal.id"), nullable=False)
    tanggal = db.Column(db.Date, nullable=False)              # tanggal pertemuan
    waktu_tap = db.Column(db.DateTime, nullable=False, default=datetime.now)  # disimpan/ditampilkan ISO 8601
    status = db.Column(db.String(10), nullable=False)         # hadir / terlambat

    mahasiswa = db.relationship("Mahasiswa")
    jadwal = db.relationship("Jadwal")

    # Anti-duplikat: satu mahasiswa hanya sekali per jadwal per tanggal
    __table_args__ = (
        db.UniqueConstraint("mahasiswa_id", "jadwal_id", "tanggal", name="uq_presensi_harian"),
    )
