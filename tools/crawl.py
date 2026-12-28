import re,subprocess,concurrent.futures as c,html
from urllib.parse import quote,unquote
g=lambda u:subprocess.run(["curl","-s","-b","beget=begetok","-w","%{http_code}",u],capture_output=True).stdout.decode(errors="replace")
U="https://sk-derevyanko.ru";L=[]
for m in re.findall("<loc>(.*?)</loc>",g(U+"/sitemap.xml")):L+=re.findall("<loc>(.*?)</loc>",g(m))
bad=[];A=set()
def f(u):
    s=g(u);return u,s
with c.ThreadPoolExecutor(6) as e:
    for u,s in e.map(f,L):
        if s[-3:]!="200" or "noindex" in s:bad.append((u,s[-3:]))
        d=unquote(u[len(U):])
        for r in re.findall(r'(?<![\w-])(?:href|src)="([^"#?]+)',s):
            if not re.match("https?:|tel:|mailto:|data:",r):
                import posixpath;A.add(posixpath.normpath(posixpath.join(d,unquote(html.unescape(r))))+("/" if r.endswith("/") else ""))
def h(p):
    p=p.replace("//","/");return p,subprocess.run(["curl","-s","-o","/dev/null","-b","beget=begetok","-w","%{http_code}",U+quote(p)],capture_output=True,text=True).stdout
with c.ThreadPoolExecutor(6) as e:B=[x for x in e.map(h,sorted(A)) if x[1]!="200"]
print("в sitemap",len(L),"плохих",bad,"| ссылок и файлов",len(A),"не 200:",B[:10])
