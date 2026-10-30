"""Native empty-list/status initialization for the E120 edit dependency fixture.

SPDX-License-Identifier: MIT
No media catalog, directory contents, storage backend or device is supplied.
"""
import struct
from e120_lab.lab import require
from e120_lab.current_settings import invoke

LISTS=0xA1C3D5AC
STATUS=0xA1C4678C


def initialize(state):
    state.ram('native_empty_runtime_lists',LISTS,b'\xa5'*120)
    state.ram('native_runtime_status',STATUS,b'\xa5'*52)
    _,first=invoke(state,0x60548AE2,0xC0,8)
    pointers=struct.unpack('<5I',state.read(LISTS+100,20))
    require(pointers==tuple(LISTS+i for i in (0,80,40,20,60)),
            'Native list pointer order differs')
    for pointer in pointers:
        require(state.read(pointer+8,12)==bytes(12) and
                struct.unpack('<H',state.read(pointer+2,2))[0]==1,
                'Runtime list was not natively initialized empty')
    _,second=invoke(state,0x6054915A,0xF0,20,{'d0':0})
    require(state.read(STATUS,52)==bytes(52),'Native status clear differs')
    return dict(list_initializer='0x60548ae2',status_reset='0x6054915a',
        list_pointers=[hex(p) for p in pointers],status_address=hex(STATUS),
        status_bytes=52,native_instructions=first+second,
        scope='Native empty software-list/status scenario; no actual card or filesystem state, catalog loading or persistent deletion.')


def initialize_edit_controls(state):
    state.ram('edit_control_word',0x6186298E,b'\xa5'*2)
    _,flag_steps=invoke(state,0x6029D4F8,0,0)
    require(state.read(0x6186298E,2)==b'\x01\0','Native edit-control initializer differs')
    state.ram('edit_contexts',0x61862990,b'\xa5'*156)
    _,context_steps=invoke(state,0x6029D745,0xE0,16)
    for index,phase in ((0,1),(1,65535)):
        expected=bytearray(76)
        struct.pack_into('<H',expected,68,2000)
        struct.pack_into('<H',expected,72,phase)
        require(state.read(0x61862990+76*index,76)==expected,'Native edit-context reset differs')
    require(state.read(0x61862A28,4)==b'\0\0\x01\0','Native edit-context indices differ')
    return dict(control_initializer='0x6029d4f8',contexts_initializer='0x6029d745',
        native_instructions=flag_steps+context_steps,control_word=1,contexts=2,
        scope='Native reset values only; neither full MCON startup nor transaction completion is asserted.')


def initialize_record_caches(state,image,records):
    """Execute original cache clear/bank binding prefix, before command 3505.

    The original continuation determines cache enablement through another
    subsystem; that part is NOT executed. The existing explicit enable fixture
    is retained. This initializer must only be used before an edit starts.
    """
    from e120_lab.native_probe import BASE,CALLER,SP,SAVED
    state.ram('record_cache_default',0xA1C187D0,b'\xa5'*2)
    state.ram('additional_record_caches',0xA1C197E4,b'\xa5'*(0xA1C19EE0-0xA1C197E4))
    state.write(0xA1C187D4,b'\xa5'*(1028*4))
    state.write(CALLER,b'\xdd'+struct.pack('<i',0x602CB509-CALLER)+bytes((0x80,8)))
    state.regs=dict(SAVED,pc=CALLER,sp=SP,psw=0)
    before=state.steps
    result=state.run({0x602CB5D4},limit=50000)
    require(result['status']=='breakpoint' and state.regs['pc']==0x602CB5D4,
            f'Native cache initialization prefix failed: {result.get("fault")}')
    require(state.read(0xA1C187D0,2)==image[0x603AC092-BASE:0x603AC094-BASE],
            'Native cache default copy differs')
    ranges=((0xA1C187D4,1028),(0xA1C197E4,19),(0xA1C19830,23),
            (0xA1C1988C,22),(0xA1C198E4,120),(0xA1C19AC4,263))
    for address,count in ranges:
        require(state.read(address,count*4)==bytes(count*4),'Native cache clear differs')
    actual=struct.unpack('<3I',state.read(0x61871804,12))
    require(actual==tuple(records[k][0] for k in (0x85D4,0x8B64,0x8B54)),
            'Native bank pointer binding differs')
    return dict(entry='0x602cb509',stop_before='0x602cb5d4',
        native_instructions=state.steps-before,
        cleared_pointer_counts=[n for _,n in ranges],bank_pointers=[hex(p) for p in actual],
        limitation='Bounded original prefix only; command 3505 and actual cache enable state not qualified. Pending initializer frame is discarded before starting the edit.')
