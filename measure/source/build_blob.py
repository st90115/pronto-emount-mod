"""Compile test_fw.c and write it into testbin_core.py (needs arm-none-eabi-gcc; the program itself does not)"""
import base64,subprocess,re,os,tempfile
os.chdir(os.path.dirname(os.path.abspath(__file__)))          # writes into ../testbin_core.py
with tempfile.TemporaryDirectory() as t:
    e,b=t+'/t.elf',t+'/t.bin'
    subprocess.check_call(['arm-none-eabi-gcc','-mcpu=cortex-m4','-mthumb','-mfloat-abi=soft','-Os','-Wall','-Wextra','-Wno-misleading-indentation','-ffreestanding','-ffunction-sections','-nostdlib','-T','t.ld','-Wl,-e,tick','test_fw.c','-o',e])
    subprocess.check_call(['arm-none-eabi-objcopy','-O','binary',e,b]); code=open(b,'rb').read(); assert not any(code[:40])
    assert not re.search(r'^\.bad\s+[1-9]',subprocess.check_output(['arm-none-eabi-size','-A',e],text=True),re.M)
    sy={l.split()[2]:int(l.split()[0],16) for l in subprocess.check_output(['arm-none-eabi-nm',e],text=True).splitlines() if len(l.split())==3}
z=base64.b85encode(code[40:]).decode(); txt='SYM=dict('+','.join('%s=0x%08X'%(k,sy[k]) for k in('tick','msg','fnkey'))+')\nCODE=(\n'+''.join('    %r\n'%z[i:i+150] for i in range(0,len(z),150))+'    )\n'
s=open('../testbin_core.py',encoding='utf-8').read(); a='# >>> test_fw.c, compiled (written by build_blob.py)\n'; i=s.index(a)+len(a); j=s.index('# <<<\n'); open('../testbin_core.py','w',encoding='utf-8',newline='\n').write(s[:i]+txt+s[j:]); print(len(code),'bytes')
