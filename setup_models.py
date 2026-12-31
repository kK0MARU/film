"""Install Kokoro v1 without replacing a working local model on download failure."""
import hashlib
from pathlib import Path
from urllib.request import urlopen
import shutil

FILES={"kokoro-v1.0.onnx":"7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
       "voices-v1.0.bin":"bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}
def valid(path,digest):
    if not path.is_file():return False
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()==digest
if __name__=='__main__':
    for name,digest in FILES.items():
        dest=Path(__file__).resolve().parent/name
        if valid(dest,digest):continue
        tmp=dest.with_suffix(dest.suffix+'.part')
        print('Downloading',name)
        with urlopen('https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'+name,timeout=120) as conn, tmp.open('wb') as file:
            shutil.copyfileobj(conn,file)
        if not valid(tmp,digest):raise ValueError('Model checksum mismatch')
        if dest.exists():
            backup=dest.with_suffix(dest.suffix+'.backup')
            if backup.exists():raise FileExistsError('Keep or rename the previous model backup first')
            dest.rename(backup)
        tmp.replace(dest)
