/* CFGLEN = length of the settings block in front of the code (given on the command line by build_blob.py) */
SECTIONS{ .text 0x080238DC : { cfg = .; . = . + CFGLEN; KEEP(*(.text.tick)) KEEP(*(.text.photo)) KEEP(*(.text.*)) *(.text*) *(.rodata*) . = ALIGN(4); } /DISCARD/ : { *(.ARM.*) *(.comment) } .bad : { *(.data*) *(.bss*) } }
