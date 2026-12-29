"""Policy model for a future virtual LIST.TXT. No card access."""
import re

def list_for_boot(files, explicit=None):
    if explicit is not None:
        if len(explicit)>512:raise ValueError('oversized list')
        return explicit
    entries=sorted((f for f in files if re.fullmatch(r'[A-Za-z0-9_-][A-Za-z0-9_.-]{0,26}\.s5p',f,re.I|re.ASCII)
                    and '..' not in f),key=str.upper)
    if len(entries)>8 or len(set(f.upper() for f in entries))!=len(entries):
        raise ValueError('choose an explicit list')
    return ''.join(f+'\n' for f in entries).encode('ascii')

def check(Replay,trial,stock,listing,b,looks):
    files={**stock,'ROKI.S5P':b,'.trash.s5p':b,'._A.S5P':b,'nested/T.S5P':b}
    m=list_for_boot(reversed(list(files)))
    assert m==list_for_boot(files)
    r=Replay(trial,files,m,looks)
    assert r.loaded==6 and not r.bad
    r.check(32,1,looks[0][1])
    for explicit in (listing+b'#ROKI.S5P\n',b''):
        r=Replay(trial,files,list_for_boot(files,explicit),looks)
        assert not r.owner and not r.bad and r.loaded==(5 if explicit else 0)
    for extras in (['roki.s5p'],['X.S5P','Y.S5P','Z.S5P']):
        try:list_for_boot(list(files)+extras)
        except ValueError:pass
        else:raise AssertionError(extras)
    print('PASS virtual list model, explicit opt-outs, ambiguous names and capacity')
