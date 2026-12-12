from pathlib import Path
import os,subprocess,sys
os.chdir(Path(__file__).resolve().parent)
os.environ['OPENBLAS_NUM_THREADS']='1'
for name in ['chain','summarize','controls','stress','fanout','combined','paired','object_lab','charts']:
    subprocess.run([sys.executable,name+'.py'],check=True)
