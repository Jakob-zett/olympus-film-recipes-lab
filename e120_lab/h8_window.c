/* SPDX-License-Identifier: MIT
 * Small bounded adapter for GNU's GPL-3.0-or-later H8 disassembler.
 * The linked executable inherits the GNU library's licensing requirements.
 * Accepts hex bytes only; does not open devices or execute target code.
 */
#include "config.h"
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <stdarg.h>
#include <errno.h>
#include <ctype.h>
#include "dis-asm.h"

extern int print_insn_h8300s(bfd_vma, disassemble_info *);
static unsigned char bytes[4096];
static size_t count;
static bfd_vma origin;
struct output { char text[1024]; size_t used; };

_Noreturn void opcodes_assert(const char *file,int line) {
    fprintf(stderr,"GNU disassembler assertion: %s:%d\n",file,line);
    exit(3);
}

static int emit(void *stream, const char *format, ...) {
    struct output *out = stream;
    va_list args; va_start(args,format);
    int n = vsnprintf(out->text+out->used,sizeof(out->text)-out->used,format,args);
    va_end(args);
    if (n<0 || (size_t)n>=sizeof(out->text)-out->used) exit(3);
    out->used+=(size_t)n;
    return n;
}
static int read_bytes(bfd_vma address, bfd_byte *out, unsigned int length,
                      struct disassemble_info *info) {
    (void)info;
    if (address<origin || address-origin>count || length>count-(address-origin)) return EIO;
    memcpy(out,bytes+(size_t)(address-origin),length);
    return 0;
}
static void read_error(int status,bfd_vma address,struct disassemble_info *info) {
    (void)status; (void)address; (void)info;
}
int main(int argc,char **argv) {
    if (argc!=3) return 2;
    char *end=NULL; errno=0;
    origin=strtoull(argv[1],&end,0);
    size_t chars=strlen(argv[2]);
    if (errno || !end || end==argv[1] || *end || !chars || chars%2 || chars/2>sizeof(bytes) ||
        origin>0xffffff || chars/2>0x1000000-origin) return 2;
    count=chars/2;
    for (size_t i=0;i<count;i++) {
        if (!isxdigit((unsigned char)argv[2][2*i]) || !isxdigit((unsigned char)argv[2][2*i+1])) return 2;
        char pair[3]={argv[2][2*i],argv[2][2*i+1],0};
        bytes[i]=(unsigned char)strtoul(pair,NULL,16);
    }
    disassemble_info info; memset(&info,0,sizeof(info));
    struct output out;
    info.stream=&out; info.fprintf_func=emit;
    info.read_memory_func=read_bytes; info.memory_error_func=read_error;
    for (size_t at=0;at<count;) {
        memset(&out,0,sizeof(out));
        int size=print_insn_h8300s(origin+at,&info);
        if (size<=0 || (size_t)size>count-at) return 4;
        printf("%08llx\t%d\t%s\n",(unsigned long long)(origin+at),size,out.text);
        at+=(size_t)size;
    }
    return 0;
}
