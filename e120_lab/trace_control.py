"""Original E120 itrace control setter/query, with explicit diagnostic fixtures.

SPDX-License-Identifier: MIT
No claim about the camera's default trace state or complete startup.
"""
import struct
from e120_lab.lab import require
from e120_lab.native_probe import BASE
from e120_lab.current_settings import invoke

ADDRESS=0xA1C286F4
SET=0x60509AD2
QUERY=0x60509B3F


def initialize(state,image,enabled=0,mode=2):
    require(struct.unpack_from('<2I',image,0x60617064-BASE)==(0x60509CD7,0x60616FF6)
            and image[0x60616FF6-BASE:0x60616FF6-BASE+7]==b'itrace\0',
            'Native itrace command registration differs')
    require(image[0x60509D0F-BASE:0x60509D14-BASE]==b'\xcd\xc3\xfd\x80\x04',
            'Native itrace setter call differs')
    state.ram('itrace_control_fixture',ADDRESS,b'\xa5'*4)
    _,steps=invoke(state,SET,0x80,4,{'d0':enabled,'d1':mode})
    expected=(int(bool(enabled&65535)),min(mode&65535,2))
    actual=struct.unpack('<2H',state.read(ADDRESS,4))
    require(actual==expected,'Native itrace state differs')
    return dict(command='itrace',setter=hex(SET),query=hex(QUERY),
        input_enabled=enabled,input_mode=mode,stored_enabled=actual[0],stored_mode=actual[1],
        native_instructions=steps,scope='Explicit diagnostic-control scenario set through original code; not an observed or inferred boot default.')


def reset_manager_state(state,image,fill=0xA5):
    require(image[0x6050AC2B-BASE:0x6050AC30-BASE]==b'\xcd\x2b\x0a\x00\x04',
            'Native manager reset call differs')
    state.ram('native_manager_control_state',0xA1C2B048,bytes([fill])*6)
    _,steps=invoke(state,0x6050B656,0,4)
    require(state.read(0xA1C2B048,6)==bytes(6),'Native manager-state reset differs')
    return dict(entry='0x6050b656',caller='0x6050ac2b',native_instructions=steps,
                initial_fill=fill,reset_bytes=6,
                scope='Original six-byte manager control reset only; remaining manager objects and scheduler are not initialized.')


def qualify(image):
    from e120_lab.runtime import E120State
    cases=[]
    for enabled,mode in ((0,0),(0,2),(1,0),(1,1),(1,2),(1,3),(65535,65535),(65536,65536)):
        state=E120State(image,SET,0x80,4)
        proof=initialize(state,image,enabled,mode);queries=[]
        for requested in (0,1,2,3,65535):
            actual,steps=invoke(state,QUERY,0x80,4,{'d0':requested})
            expected=int(bool(enabled&65535) and (min(mode&65535,2)==2 or min(mode&65535,2)==requested))
            require(actual==expected,'Native itrace query differs')
            queries.append(dict(requested=requested,result=actual,native_instructions=steps))
        cases.append(dict(setter=proof,queries=queries))
    return cases
