"""Execute native object-status and STB_EXTERNAL reset-state initialization.

SPDX-License-Identifier: MIT
Software reset state only; no device registration, worker task or camera.
"""
import struct
from e120_lab.lab import require
from e120_lab.native_probe import BASE
from e120_lab.current_settings import invoke


def initialize(state,image):
    require(image[0x60397B07-BASE:0x60397B07-BASE+13]==b'STB_EXTERNAL\0',
            'Native module label differs')
    state.ram('object_status_slots',0xA1BFFDB4,b'\xa5'*4)
    _,object_steps=invoke(state,0x60146478,0x80,4)
    require(state.read(0xA1BFFDB4,4)==bytes(4),'Object status reset failed')
    state.ram('stb_reset_state',0x618694BC,b'\xa5'*0x2BC)
    state.ram('stb_aux_reset_0',0x61869490,b'\xa5'*2)
    state.ram('stb_aux_reset_1',0x618692E4,b'\xa5'*2)
    _,steps=invoke(state,0x602B2D5E,0x80,8)
    require(state.read(0x61869538,1)==b'\0','STB byte reset differs')
    # The enclosing initializer clears the second frontier field after this
    # routine returns, before starting its worker. Execute that exact excerpt.
    state.regs['pc']=0x602B27D5
    result=state.run({0x602B27DC},limit=10)
    require(result['status']=='breakpoint' and state.regs['pc']==0x602B27DC and
            state.read(0x618696FC,2)==bytes(2),'Enclosing state reset differs')
    fallback=struct.unpack('<I',state.read(0x61869548,4))[0]
    return dict(module_label='STB_EXTERNAL',object_status_initializer='0x60146478',
        state_initializer='0x602b2d5e',enclosing_excerpt=['0x602b27d5','0x602b27dc'],
        native_instructions=object_steps+steps+result['completed'],
        state_byte_61869538=0,state_halfword_618696fc=0,
        fallback_parameter_record='0x63a4',fallback_value=hex(fallback),
        limitations='Native reset state with unregistered object slots; no physical attachment state, worker initialization or subsequent device events proven.')
