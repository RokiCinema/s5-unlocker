/* Validate the native menu and cache before proposing a prefix change. */
static S5U_CODE int dcf_plan(const uint8_t *menu, const uint8_t *table,
                             const char wanted[4], uint8_t proposed[20]) {
    if (!menu || !table || !wanted || !proposed || menu[0]!=1 ||
        table[18]!=1 || table[19]!=0 || table[6]!='P' || table[12]!='_' ||
        table[5] || table[10] || table[11] || table[16] || table[17]) return -1;
    if(wanted[0]<'A'||wanted[0]>'Z') return -1;
    for(unsigned i=0;i<5;i++)
        if(!table[i] || table[i]!=menu[2+i*2]) return -1;
    for(unsigned i=0;i<3;i++)
        if(wanted[i+1]<'0'||wanted[i+1]>'9'||!table[7+i]||
           table[7+i]!=table[13+i] || table[7+i]!=menu[14+i*2]) return -1;
    for(unsigned i=0;i<20;i++) proposed[i]=table[i];
    for(unsigned i=0;i<4;i++) proposed[6+i]=(uint8_t)wanted[i];
    return 0;
}
