"""Public-domain USGS archive and optional Commons CC0 search."""
import io
import hashlib
import json
import re
import time
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from PIL import Image, ImageOps
from narration import HOME

MEDIA={
 0:('791','51954022b23b94d55eff9b994497678e135e0f4c86c20e719c78cd93d8a24d59','view-through-skylight-lava-tube'),
 2:('842','1ce776b6b788f39b480eec42b7375741e45b399922f18a444a2b66d14cf81ee8','lava-flow-activity-1'),
 3:('2184','e7c8856fd65e3f045c7b445fcafff4ba475439ae47a1f6fa3b434c761e025798','kilauea-volcano-usa-overlight-lower-east-rift-zone'),
 6:('3178','2f8f6ff5378d73bf56d7d8bc63372b1ba4b4c6b53aee558c000eaad596eec64c','kilauea-volcano-halemaumau-lava-lake-inlet-april-13-2021')
}
USGS='usgs-ocapsv2-public-output-media.s3.us-west-2.amazonaws.com'
def permitted(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname in ('commons.wikimedia.org','upload.wikimedia.org',USGS) and p.port in (None,443)

class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not permitted(newurl):raise ValueError('Unexpected host')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def get(url,limit,timeout=12):
    if not permitted(url):raise ValueError('Unexpected source')
    req=Request(url,headers={'User-Agent':'FilmStudio/0.2 (https://github.com/kK0MARU/film)'})
    with build_opener(SafeRedirect).open(req,timeout=timeout) as response:
        b=response.read(limit+1)
        if len(b)>limit:raise ValueError('Response too large')
        return b

def archive():
    folder=HOME/'.stock'
    folder.mkdir(exist_ok=True)
    for i,(ident,digest,slug) in MEDIA.items():
        dest=folder/f'stock{i}.mp4'
        if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest()==digest:continue
        name='multimediaFile-'+ident
        url=f'https://{USGS}/assets/palladium/production/s3fs-public/atoms/video/{name}/MP4/{name}.mp4'
        try:
            b=get(url,30000000,40)
            if hashlib.sha256(b).hexdigest()!=digest:raise ValueError('Source changed')
            dest.write_bytes(b)
        except (OSError,ValueError) as e:
            print(f'Optional footage unavailable ({slug}): {e}. Using illustration.')

def commons(query,folder,seen):
    params=dict(action='query',generator='search',gsrsearch=query+' filetype:bitmap haswbstatement:P275=Q6938433',
                gsrnamespace=6,gsrlimit=10,prop='imageinfo',iiprop='url|extmetadata|size|mime',iiurlwidth=1920,format='json')
    for attempt in range(2):
        data=json.loads(get('https://commons.wikimedia.org/w/api.php?'+urlencode(params),3000000))
        if not data.get('error'):break
        if attempt or data['error'].get('code')!='cirrussearch-too-busy-error':
            raise ValueError(data['error'].get('code','Search unavailable'))
        time.sleep(2)
    pages=list(data.get('query',{}).get('pages',{}).values())
    for page in sorted(pages,key=lambda p:p.get('index',99)):
        info=page['imageinfo'][0]
        meta=info.get('extmetadata',{})
        license=meta.get('LicenseShortName',{}).get('value','')
        url=meta.get('LicenseUrl',{}).get('value','')
        if license.upper()!='CC0' or not re.match(r'^https?://creativecommons.org/publicdomain/zero/1\.0/',url):continue
        if info['width']<960 or info['height']<500 or info['width']<info['height'] or info['mime'] not in ('image/jpeg','image/png'):continue
        src=info['descriptionurl']
        if src in seen:continue
        for link in dict.fromkeys([info.get('thumburl',info['url']),info['url']]):
            try:
                raw=get(link,14000000)
                im=Image.open(io.BytesIO(raw))
                if im.width*im.height>32000000:continue
                im=ImageOps.exif_transpose(im).convert('RGB')
                im.thumbnail((3000,2400))
                path=folder/(hashlib.sha256(raw).hexdigest()[:20]+'.jpg')
                im.save(path,quality=94)
                seen.add(src)
                return path,dict(page=src,license='CC0',license_url=url,query=query)
            except (OSError,ValueError,Image.DecompressionBombError):continue
    return None

if __name__=='__main__':archive()
