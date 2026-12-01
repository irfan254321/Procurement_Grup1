"""Explicit local recovery for demo accounts initialized on another laptop."""
from database.accounts import initial_password
from manage_accounts import main
from paths import WORLD_DATABASE
from database.storage import connect


def run():
    main(['init','--mode','demo'])
    main(['reset','--all','--mode','demo'])
    print('\nID LOGIN | PASSWORD DEMO')
    with connect(WORLD_DATABASE) as db:
        for username, company in db.execute('SELECT username,company_slug FROM users WHERE active=1 ORDER BY username'):
            print(username + ' | ' + initial_password(company,mode='demo'))
    print('\nSesi lama dicabut. Login kembali menggunakan password pada akun-lokal.md; tidak wajib ganti password demo.')
    print('Transaksi dan persetujuan pengadaan tetap tersimpan.')


if __name__ == '__main__':
    run()
