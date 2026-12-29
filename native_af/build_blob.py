# -*- coding: utf-8 -*-
"""Compile naf.c (new focus procedure) and stop_only.c (its stop control on its own) for their fixed place behind the header and write them
into pronto_core.py (needs arm-none-eabi-gcc; the editor itself does not).  Only one of the two goes into a BIN.
   python build_blob.py [path of pronto_core.py]"""
import base64,os,re,subprocess,sys,tempfile
here=os.path.dirname(os.path.abspath(__file__)); core=sys.argv[1] if len(sys.argv)>1 else os.path.join(here,'..','pronto_core.py')
txt=''
for src,name,CFG_LEN,want in (('naf.c','NAF',156,['tick','photo','favg','fpos','frep','mstall','mpid','vdpos','q05','q06','fix3b']),
                              ('stop_only.c','PST',44,['tick','favg','fpos','frep','mstall','mpid','start','near_'])):
    with tempfile.TemporaryDirectory() as t:
        elf,b=os.path.join(t,'n.elf'),os.path.join(t,'n.bin')
        subprocess.check_call(['arm-none-eabi-gcc','-mcpu=cortex-m4','-mthumb','-mfloat-abi=soft','-Os','-Wall','-Wextra','-Wno-implicit-fallthrough','-Wno-misleading-indentation','-Wno-parentheses','-Wno-unused-local-typedefs','-ffreestanding','-ffunction-sections','-nostdlib','-I'+here,'-T',os.path.join(here,'l.ld'),'-Wl,--defsym=CFGLEN=%d'%CFG_LEN,'-Wl,-e,tick',os.path.join(here,src),'-o',elf])
        subprocess.check_call(['arm-none-eabi-objcopy','-O','binary',elf,b]); code=open(b,'rb').read()
        sec=subprocess.check_output(['arm-none-eabi-size','-A',elf],text=True); assert not re.search(r'^\.bad\s+[1-9]',sec,re.M),sec            # no variables outside the struct at 0x20002000
        sy={l.split()[2]:int(l.split()[0],16) for l in subprocess.check_output(['arm-none-eabi-nm',elf],text=True).splitlines() if len(l.split())==3}
    base=sy['cfg']; code=code+bytes(-len(code)%4); assert not any(code[:CFG_LEN])
    txt+=name+"_SYM=dict("+','.join('%s=0x%08X'%(k,sy[k]) for k in want)+")\n"
    z=base64.b85encode(code[CFG_LEN:]).decode(); txt+=name+"_CODE=(\n"+''.join("    %r\n"%z[i:i+160] for i in range(0,len(z),160))+"    )\n"
    print('%s: 0x%08X, %d bytes'%(src,base,len(code)))
s=open(core,encoding='utf-8',newline='').read(); a='# >>> native_af code (written by native_af/build_blob.py)\n'; e='# <<< native_af code\n'
i,j=s.index(a)+len(a),s.index(e); s=s[:i]+txt+s[j:]; open(core,'w',encoding='utf-8',newline='').write(s)
