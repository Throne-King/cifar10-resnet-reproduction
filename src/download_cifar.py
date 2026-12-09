import urllib.request, time, os
files = {
 'data/cifar10_train.parquet':'https://huggingface.co/datasets/uoft-cs/cifar10/resolve/main/plain_text/train-00000-of-00001.parquet',
 'data/cifar10_test.parquet':'https://huggingface.co/datasets/uoft-cs/cifar10/resolve/main/plain_text/test-00000-of-00001.parquet',
}
for path,url in files.items():
    if os.path.exists(path) and os.path.getsize(path)>1000000:
        print('exists', path, os.path.getsize(path)); continue
    t=time.time(); n=0
    req=urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=60) as r, open(path,'wb') as f:
        total=int(r.headers.get('Content-Length') or 0)
        while True:
            b=r.read(1048576)
            if not b: break
            f.write(b); n+=len(b)
            if n%(20*1048576)<1048576:
                print(f'{path}: {n/1048576:.0f}/{total/1048576:.0f} MB, {n/1024/(time.time()-t):.0f} KB/s', flush=True)
    print('DONE', path, round(n/1048576,1), 'MB', round(time.time()-t,1), 's')
