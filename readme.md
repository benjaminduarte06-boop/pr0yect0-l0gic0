# PASO 1 - CREAR ENTORNO VIRTUAL
python -m venv .venv

# PASO 2 - ACTIVAR EL ENTORNO VIRTUAL
source .venv/bin/activate

# PASO 3 - INSTALAR LIBRERÍAS EN EL ENTORNO VIRTUAL
python -m pip install -r requirements.txt

# PASO 4 - INICIA EL .PY
python crear_bd_con_admin.py

# PASO 5 - INICIA EL .PY
python datos_para_probar_sistema.py

# PASO 6 - INICIA EL .PY
python run.py