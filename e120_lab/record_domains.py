"""Add the native parameter-default record domain to the bounded E120 fixture.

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


def attach(state,image):
    # Native 60076195 loads this exact source pointer for the parameter domain.
    require(image[0x60076195-BASE:0x6007619B-BASE]==b'\xfc\xcc'+struct.pack('<I',SOURCE),
            'Native parameter-domain source binding differs')
    state.ram('parameter_source_directory',TEMP_DIRECTORY,bytes(32768),aliases=False)
    invoke(state,0x600760D6,0xF0,44,{'a0':SOURCE,'a1':0,'d0':TEMP_DIRECTORY})
    source_dir=state.read(TEMP_DIRECTORY,32768)
    original=state.read(DIRECTORY,32768);keys=[]
    for offset in range(0,32768,8):
        key,count,source=struct.unpack_from('<HHI',source_dir,offset)
        if not source:continue
        require(original[offset:offset+8]==bytes(8),'Parameter domain collides with existing records')
        keys.append(key)
    require(0x7B62 in keys,'Required record is absent from native parsed parameter domain')
    state.ram('parameter_payload',PAYLOAD,b'\xa5'*CAPACITY,aliases=False)
    invoke(state,0x600760D6,0xF0,44,{'a0':SOURCE,'a1':PAYLOAD,'d0':DIRECTORY})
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
                PAYLOAD<=destination<destination+size<=PAYLOAD+CAPACITY,'Unreviewed record bounds')
        data=image[source-BASE:source-BASE+size]
        state.write(destination,data);extent=max(extent,destination+size-PAYLOAD)
        if key==0x7B62:required=dict(record=hex(key),count=count,width=width,
            stock_payload=hex(source),fixture_payload=hex(destination),stock_bytes=data.hex())
    return dict(source=hex(SOURCE),source_binding_instruction='0x60076195',
        parsed_records=len(keys),allocated_payload_bytes=extent,required_record=required,
        existing_descriptors_preserved=True,
        limitation='Exact ROM defaults copied into natively laid-out test RAM; device overrides, complete boot and semantic meaning of 0x7b62 remain unqualified.')
