from pathlib import Path
from urllib.request import urlretrieve
for name in ("kokoro-v1.0.onnx","voices-v1.0.bin"):
    if not Path(name).exists():
        urlretrieve("https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"+name,name+".part")
        Path(name+".part").replace(name)
