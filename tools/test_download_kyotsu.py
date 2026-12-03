import sys; import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import download_kyotsu as d
idx='''<main><a href="r8/r8_honshiken_mondai.html">令和８年度 本試験の問題</a><a href="r8/r8_honsiken_seikai.html">令和８年度 本試験の正解</a>
<a href="r8/r8_tuisaishiken_mondai.html">令和８年度 追・再試験の問題</a><a href="r7/r7_honshiken_mondai.html">令和７年度 本試験の問題</a></main>'''
mondai='''<table><tr><th>教科</th><th>問題冊子の表紙</th><th>問題</th></tr>
<tr><td>国語</td><td><a href="/albums/abm.php?d=1&f=a1.pdf">国語(PDF)</a>（PDF）(784 KB)</td><td><a href="/albums/abm.php?d=1&f=a2.pdf">国語(PDF)</a>（PDF）(2.6 MB)</td></tr>
<tr><td rowspan="3">外国語</td><td><a href="/albums/abm.php?f=c.pdf">英語（リーディング）(PDF)</a></td><td><a href="/albums/abm.php?f=r.pdf">リーディング(PDF)</a></td></tr>
<tr><td><a href="/albums/abm.php?f=lc.pdf">英語（リスニング）(PDF)</a></td><td><a href="/albums/abm.php?f=l.pdf">リスニング(PDF)</a><a href="/albums/abm.php?f=x.mp3">音声問題(mp3)</a></td></tr>
<tr><td><a href="/albums/abm.php?f=b.pdf">別冊(PDF)</a></td><td><a href="/albums/abm.php?f=g.pdf">ドイツ語(PDF)</a></td></tr>
<tr><td>情報</td><td><a href="/albums/abm.php?f=ic.pdf">情報(PDF)</a></td><td><a href="/albums/abm.php?f=i.pdf">情報Ⅰ(PDF)</a></td></tr></table>'''
seikai='''<table><tr><th>教科</th><th></th><th>正解</th></tr><tr><td rowspan="2">外国語</td><td>英語</td><td><a href="/albums/abm.php?f=ra.pdf">リーディング(PDF)</a>(27.8KB)</td></tr>
<tr><td><a href="/albums/abm.php?f=ga.pdf">ドイツ語(PDF)</a></td></tr></table>'''
pages={'https://www.dnc.ac.jp/kyotsu/kakomondai/':idx,'https://www.dnc.ac.jp/kyotsu/kakomondai/r8/r8_honshiken_mondai.html':mondai,'https://www.dnc.ac.jp/kyotsu/kakomondai/r8/r8_honsiken_seikai.html':seikai}
d.get=lambda u: pages[u].encode()
f=d.pages({8},False); assert [(y,e,k) for y,e,k,_ in f]==[(8,'本試験','問題'),(8,'本試験','正解')], f
assert len(d.pages({8,7},True))==4
m=list(d.targets(f[0][3],'問題',None,False)); names=[n for n,_ in m]
assert names==['問題_国語.pdf','問題_リーディング.pdf','問題_リスニング.pdf','問題_ドイツ語.pdf','問題_情報Ⅰ.pdf'], names
assert dict(m)['問題_リーディング.pdf'].endswith('f=r.pdf')
c=[n for n,_ in d.targets(f[0][3],'問題',None,True)]; assert '表紙_英語（リーディング）.pdf' in c and '表紙_別冊.pdf' in c, c
s=[n for n,_ in d.targets(f[1][3],'正解',['リーディング'],False)]; assert s==['正解_リーディング.pdf'], s
s=[n for n,_ in d.targets(f[1][3],'正解',None,False)]; assert s==['正解_リーディング.pdf','正解_ドイツ語.pdf'], s
print('ok')
s=[n for n,_ in d.targets(f[0][3],'問題',['情報I'],False)]; assert s==['問題_情報Ⅰ.pdf'], s
print('ok2')
