import os

VALID_VALUES_TO_AUTOFILL = ['1', 1, 0, '0', '2', 2, '01', 'MX', '000001', 'REMESSA', 'COBRANCA', '9', 9, 'Zero', 'Zeros']

AMORTIZATION_STRS_LIST = [
        'PGTO - FIDC IRON II SR',
        'PGTO IRON CAPITAL SPECIAL OPPOTUNITIES II FIDC - SEN',
        'PGTO - IRON CAPITAL SPECIAL OPPOTUNITIES II FIDC - SEM',
        'PGTO VOLPATO FIDC',
        'PGTO - IRON C. S. O. II SR',
        'PGTO - VOLPATO FIDC',
        'PGTO - IRON C S O II SR',
        'PGTO - IRON II SR',
        'PGTO IRON CAPITAL SPECIAL OPPORTUNITIES II FIDC SENIOR',
        'PGTO - IRON CAPITAL SPECIAL OPPORTUNITIES II FIDC - SEM',
        'PGTO - FIDC IRON CAPITAL SPECIAL II - SR',
        'Devolução, pgto de boleto sem registro 08/12/2022',
        'PGTO - IRON C S O II FIDC - SEN',
        'PGTO - IRON C S O II FIDC - SEM',
        'PGTO -  IRON C S O II FIDC - SEN',
        'PGTO -  IRON CAPITAL SPECIAL OPPORTUNITIES II FIDC SEN',
        'PGTO -  VOLPATO FIDC'
    ]

current_path = os.getcwd()

# Join paths using os.path.join
file_path = os.path.join(current_path, "dashboard", "files")

# Normalize the path to use forward slashes
FILE_PATH = os.path.normpath(file_path).replace('\\', '/')

# path = os.getcwd()
# normalized_path = os.path.normpath(path).replace('\\', '/')
# FILE_PATH = f"{normalized_path}//dashboard//files//"

FUNDS_WITH_CCB = ['FIDC VOLPATO']