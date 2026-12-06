"""
Logika inti sistem absensi KTM.
Sengaja dipisah dari database supaya mudah diuji dan mudah dijelaskan di Bab IV.
"""
from datetime import datetime, time, timedelta

NAMA_HARI = ["Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu"]

TOLERANSI_TERLAMBAT_MENIT = 15   # grace period (sesuai Gap Bisnis di laporan)
TAP_AWAL_MENIT = 10              # tap boleh dilakukan sebelum kelas dimulai
BATAS_KEHADIRAN = 75             # persen minimal syarat UAS


def nama_hari(waktu: datetime) -> str:
    return NAMA_HARI[waktu.weekday()]


def jadwal_sedang_aktif(waktu: datetime, hari: str, jam_mulai: time, jam_selesai: time) -> bool:
    """True jika `waktu` berada dalam jendela tap untuk jadwal ini."""
    if nama_hari(waktu) != hari:
        return False
    mulai = datetime.combine(waktu.date(), jam_mulai) - timedelta(minutes=TAP_AWAL_MENIT)
    selesai = datetime.combine(waktu.date(), jam_selesai)
    return mulai <= waktu <= selesai


def tentukan_status(waktu: datetime, jam_mulai: time) -> str:
    """'hadir' jika tap masih dalam toleransi, selain itu 'terlambat'."""
    batas = datetime.combine(waktu.date(), jam_mulai) + timedelta(minutes=TOLERANSI_TERLAMBAT_MENIT)
    return "hadir" if waktu <= batas else "terlambat"


def hitung_persentase(jumlah_hadir: int, total_pertemuan: int) -> float:
    if total_pertemuan == 0:
        return 100.0
    return round(jumlah_hadir / total_pertemuan * 100, 1)


def perlu_peringatan_dini(persentase: float) -> bool:
    return persentase < BATAS_KEHADIRAN
