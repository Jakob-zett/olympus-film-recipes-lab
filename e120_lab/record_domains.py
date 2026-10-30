"""Attach exact native record domains to bounded E120 fixtures.

SPDX-License-Identifier: MIT
Only exact stock declarations/data are used; saved device-specific overrides
and full boot ordering remain unmeasured.
"""
import struct
from e120_lab.lab import require
from e120_lab.native_probe import BASE
from e120_lab.current_settings import invoke, DIRECTORY

SOURCE=0x600B0758
TEMP_DIRECTORY=0x19900000
PAYLOAD=0x19A00000
CAPACITY=0x10000


def attach(state,image,domain='parameters'):
    require(domain in ('parameters','store35','store9','parameters_primary','store0e'),'Unreviewed record domain')
    if domain=='parameters':
        root,binding,literal,opcode=SOURCE,0x60076195,SOURCE,b'\xfc\xcc'
        temporary,payload,capacity,required_key=TEMP_DIRECTORY,PAYLOAD,CAPACITY,0x7B62
    elif domain=='store35':
        root,binding,literal,opcode=0x600F8314,0x6007628A,0x600F830C,b'\xfc\xdd'
        temporary,payload,capacity,required_key=0x19B00000,0x19C00000,0x10000,0x63A4
        require(struct.unpack_from('<H',image,literal-BASE)[0]==0x35,'Store type differs')
        require(image[0x60074C67-BASE:0x60074C6C-BASE]==b'\xf8\x20\x0c\x20\x08',
                'Native default-record payload offset differs')
    elif domain=='store9':
        root,binding,literal,opcode=0x6009ECC0,0x60076220,0x6009ECB8,b'\xfc\xdd'
        temporary,payload,capacity,required_key=0x19D00000,0x19D10000,60,0xA011
        require(struct.unpack_from('<H',image,literal-BASE)[0]==9,'Store type differs')
        require(image[0x60076242-BASE:0x60076244-BASE]==b'\x80\x3c',
                'Native small-store capacity differs')
        require(image[0x60074C67-BASE:0x60074C6C-BASE]==b'\xf8\x20\x0c\x20\x08',
                'Native default-record payload offset differs')
    elif domain=='parameters_primary':
        root,binding,literal,opcode=0x6009ED3C,0x60076189,0x6009ED3C,b'\xfc\xcc'
        temporary,payload,capacity,required_key=0x1A100000,0x1A200000,0x20000,0x02E1
    else:
        root,binding,literal,opcode=0x600B2448,0x600761D3,0x600B2440,b'\xfc\xdd'
        temporary,payload,capacity,required_key=0x1A300000,0x1A400000,0x60000,0x0AA2
        require(struct.unpack_from('<H',image,literal-BASE)[0]==0x0E,'Store type differs')
        require(image[0x600761F5-BASE:0x600761FB-BASE]==b'\xfc\xcc\x00\x00\x06\x00',
                'Native store capacity differs')
        require(image[0x60074C67-BASE:0x60074C6C-BASE]==b'\xf8\x20\x0c\x20\x08',
                'Native default-record payload offset differs')
    require(image[binding-BASE:binding-BASE+6]==opcode+struct.pack('<I',literal),
            'Native record-domain source binding differs')
    state.ram(domain+'_source_directory',temporary,bytes(32768),aliases=False)
    invoke(state,0x600760D6,0xF0,44,{'a0':root,'a1':0,'d0':temporary})
    source_dir=state.read(temporary,32768)
    original=state.read(DIRECTORY,32768);keys=[]
    for offset in range(0,32768,8):
        key,count,source=struct.unpack_from('<HHI',source_dir,offset)
        if not source:continue
        require(original[offset:offset+8]==bytes(8),'Parameter domain collides with existing records')
        keys.append(key)
    require(required_key in keys,'Required record is absent from native parsed parameter domain')
    state.ram(domain+'_payload',payload,b'\xa5'*capacity,aliases=False)
    invoke(state,0x600760D6,0xF0,44,{'a0':root,'a1':payload,'d0':DIRECTORY})
    destination_dir=state.read(DIRECTORY,32768);extent=0;required=None
    for offset in range(0,32768,8):
        key,count,source=struct.unpack_from('<HHI',source_dir,offset)
        if not source:
            require(destination_dir[offset:offset+8]==original[offset:offset+8],
                    'Existing record descriptor was changed')
            continue
        found,n,destination=struct.unpack_from('<HHI',destination_dir,offset)
        require((found,n)==(key,count),'Native parameter relocation changed record identity')
        width=(key&3) or 4;size=count*width
        require(BASE<=source<source+size<=BASE+len(image) and
                payload<=destination<destination+size<=payload+capacity,'Unreviewed record bounds')
        data=image[source-BASE:source-BASE+size]
        state.write(destination,data);extent=max(extent,destination+size-payload)
        if key==required_key:required=dict(record=hex(key),count=count,width=width,
            stock_payload=hex(source),fixture_payload=hex(destination),stock_bytes=data.hex())
    return dict(domain=domain,source=hex(root),source_binding_instruction=hex(binding),
        parsed_records=len(keys),allocated_payload_bytes=extent,required_record=required,
        existing_descriptors_preserved=True,
        limitation='Exact ROM defaults copied into natively laid-out test RAM; device overrides, complete boot and semantic meanings of records remain unqualified.')
