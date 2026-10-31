"""Use the E120's declared settings arenas for address-sensitive probes. MIT.

Existing scalar fixtures use arbitrary host addresses. Native store classification
depends on address ranges; those fixtures cannot qualify that classification.
"""
import struct

from e120_lab.lab import require,sha
from e120_lab.native_probe import BASE,CALLER,SP,SAVED
from e120_lab.current_settings import DIRECTORY,PAYLOAD,invoke
from e120_lab.runtime_catalog import initialize_record_caches

POOL,GLOBALS=0xA1BE8164,0x61B5EAFC
# host payload, native working envelope, full size, original envelope, binding operand, class
ARENAS=(('mode',PAYLOAD,0x61B3CAC0,0x20000,0x600FB168,0x60076309,7),
        ('store35',0x19C00000,0x61B2CAC0,0x10000,0x600F830C,0x6007629B,6),
        ('store9',0x19D10000,0x61B5CAC0,60,0x6009ECB8,0x60076231,3),
        ('store0e',0x1A400000,0x61ACCAC0,0x60000,0x600B2440,0x600761E4,4))


def initialize(state,image,mode_records):
    directory=bytearray(state.read(DIRECTORY,32768));moved=[];expected_classes={}
    payload_sites={'mode':(0x60075F91,b'\xfc\xdd'),'store35':(0x60075F7F,b'\xfc\xdd'),
                   'store9':(0x60075F6D,b'\xfc\xdd'),'store0e':(0x60075F58,b'\xfc\xdc')}
    records=dict(mode_records)
    for name,old,working,size,source,binding,kind in ARENAS:
        require(image[binding-BASE:binding-BASE+6]==b'\xfc\xdd'+struct.pack('<I',working),
                'Native settings workspace binding differs')
        site,opcode=payload_sites[name]
        require(image[site-BASE:site-BASE+6]==opcode+struct.pack('<I',working+8),
                'Native parser payload offset differs')
        original=state.read(old,size)
        count=0
        for offset in range(0,len(directory),8):
            key,n,pointer=struct.unpack_from('<HHI',directory,offset)
            if not (old<=pointer<old+size):continue
            width=(key&3) or 4
            require(pointer+n*width<=old+size-8,'Native envelope would truncate a registered record')
            relocated=working+8+pointer-old
            struct.pack_into('<I',directory,offset+4,relocated)
            expected_classes[key]=kind;count+=1
            if key in records:
                _,extent,unit=records[key];records[key]=(relocated,extent,unit)
        require(count>0,'Missing settings payload records')
        state.regions=[r for r in state.regions if r.address!=old]
        state.ram('native_'+name+'_working_store',working,
                  image[source-BASE:source-BASE+8]+original[:size-8])
        moved.append(dict(domain=name,original_host_payload=hex(old),working_store=hex(working),
                          payload_start=hex(working+8),working_bytes=size,records=count,
                          source_header=hex(source),record_payload_preserved=True))
    state.write(DIRECTORY,directory)
    caches=initialize_record_caches(state,image,records)
    # Five original 28-byte descriptors; initial free flags are a declared cold fixture.
    state.ram('native_store_descriptor_pool',POOL,bytes(140))
    state.ram('native_store_descriptor_globals',GLOBALS,b'\xa5'*28)
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x60076189-CALLER)+bytes((0,4)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0)
    result=state.run({0x60076373},limit=10000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x60076373,
            f'Store descriptor initialization stopped: {result.get("fault")}')
    pointers=struct.unpack('<7I',state.read(GLOBALS,28))
    require(pointers[:2]==(0x6009ED3C,0x600B0758) and pointers[2:]==tuple(POOL+28*i for i in range(5)),
            'Original settings descriptor registration differs')
    expected=((0x0E,0x61ACCAC0,0x60000),(9,0x61B5CAC0,60),(0x35,0x61B2CAC0,0x10000),
              (0x2C,0x61B3CAC0,0x20000),(0,0,12))
    for pointer,(kind,working,size) in zip(pointers[2:],expected):
        require(struct.unpack('<H',state.read(pointer,2))[0]==kind and
                struct.unpack('<2I',state.read(pointer+16,8))==(working,size),
                'Original descriptor type/work/size differs')
    classes=[]
    # Check representative first/last keys per moved domain, with the real classifier.
    for kind in (3,4,6,7):
        keys=sorted(k for k,v in expected_classes.items() if v==kind)
        for key in sorted(set((keys[0],keys[-1]))):
            actual,steps=invoke(state,0x60076AA2,0xC0,12,{'d0':key})
            require(actual==kind,'Address-sensitive native store classification differs')
            classes.append(dict(record=hex(key),store_class=actual,instructions=steps))
    # Reproduce the old fixture's misclassification without dereferencing its
    # now-unmapped payload: the classifier consumes only the metadata pointer.
    key=0x8E54;at=DIRECTORY+(key>>4)*8+4
    correct=state.read(at,4);pointer=struct.unpack('<I',correct)[0]
    old_pointer=PAYLOAD+pointer-(0x61B3CAC0+8)
    state.write(at,struct.pack('<I',old_pointer))
    try:wrong,_=invoke(state,0x60076AA2,0xC0,12,{'d0':key})
    finally:state.write(at,correct)
    right,_=invoke(state,0x60076AA2,0xC0,12,{'d0':key})
    require(wrong==5 and right==7,'Old-address classification counterexample differs')
    return records,dict(moved_payloads=moved,
        old_fixture_counterexample=dict(record=hex(key),old_pointer=hex(old_pointer),
            native_pointer=hex(pointer),old_class=wrong,native_class=right),original_descriptor_prefix=['0x60076189','0x60076373'],
        descriptor_pool_initially_free=True,native_store_classes=classes,record_caches=caches,
        directory_sha256=sha(state.read(DIRECTORY,32768)),
        limits=['This relocates declared laboratory defaults and runs the descriptor initializer prefix; it is not full boot or a physical memory ownership proof.',
                'Initial free descriptor flags and complete working envelopes are fixture inputs. No checksum, storage load or save is claimed.'])
