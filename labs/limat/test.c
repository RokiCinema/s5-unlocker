// Simulates only the service exchanges used in limat.c. No IOKit linkage.
#define SIM
#include "limat.c"
#include <assert.h>
enum { NORMAL, REBUILD, REPACK, BAD_REPLY, BUSY, OTHER_BODY, PLUGIN, CUT, CANCEL, STUCK, MODE, BAD_RESTORE, BRIEF, NATIVE_OK,FORCED,IGNORED,VLOG,REC,EARLY,DIRTY };
static unsigned late;
static unsigned param,compact,ca,cb;
static int scenario,writes,pulses;
static uint16_t s[16],h[16],r,b;
static void wait_ms(unsigned n) {
    if(n==250 && scenario==CANCEL) interrupt(SIGINT);
}
static void reset(int test) {
    late=0; param=ca=cb=0; compact=1;
    scenario=test; failed=stop=writes=pulses=0;
    memset(s,0,sizeof s); memset(h,0,sizeof h);
    s[0]=h[0]=16; r=b=4;
}
static int a14_usb_exchange(void *unused,const uint8_t *tx,uint8_t *kind,uint8_t *rx,char *msg,size_t len) {
    (void)unused; (void)msg; (void)len;
    assert(tx[0]==8 && tx[2]==255 && tx[14]==sum(tx));
    uint32_t a=0; memcpy(&a,tx+4,4);
    uint16_t val=0; memcpy(&val,tx+8,2);
    *kind=8;
    if(tx[3]==0x9C) {
        writes++;
        if(a==LATE) late=val;
        else if(a==PARAM) param=val;
        else if(a==COMPACT) compact=val;
        else if(a==CA) ca=val;
        else if(a==CB) cb=val;
        else if(a==ROUTE) r=val;
        else if(a==SH) s[0]=val;
        else if(a==COEF) s[4]=val;
        else {
            assert(a==UPDATE && val==257);
            pulses++;
            if(native && scenario!=IGNORED) {
                s[0]=16+param; s[4]=param?ca:0;
                if(scenario==FORCED) compact=1;
                r=compact*4;
            }
            if(scenario==REBUILD) r=4;
            if(scenario==REPACK && s[4]) s[4]=0;
            memcpy(h,s,sizeof h);
            h[4]&=511;
            b=late && scenario!=IGNORED?late:r;
            if(scenario==BAD_RESTORE && pulses==2) b=0;
        }
        if(scenario==CUT) return -1;
        *kind=1;
        return 0;
    }
    assert(tx[3]==0x9B);
    for(size_t i=0;i<COUNT(identity);i++) if(a==identity[i].addr) val=identity[i].value;
    if(scenario==OTHER_BODY && a==identity[0].addr) val=0;
    if(scenario==PLUGIN && a==0x86595E24) val=0;
    if(a==SELECTOR) val=16;
    if(a==COMPACT || a==REQUEST) val=compact;
    if(a==HR-8) val=0x1100;
    if(a==HR-6) val=1;
    if(a==LATE) val=late;
    if(a==PARAM) val=param;
    if(a==CA) val=scenario==DIRTY?7:ca;
    if(a==CB) val=cb;
    if(a==ACTIVE) val=param<<8;
    if(a==CAL) val=scenario==FORCED?0:param;
    if(a==STYLE) val=(scenario==VLOG || scenario==REC || scenario==EARLY || (scenario==MODE && pulses))?10:9;
    if(scenario==REC || (scenario==EARLY && pulses<3)) {
        if(a==0x0B3C9510) val=3;
        if(a==0x08A9D78E) val=256;
    }
    if(a==0x08cc1820) val=0x12;
    if(a==0x0b3c9510 && scenario==BUSY) val=3;
    if(a==UPDATE) val=(scenario==STUCK && pulses)?257:256;
    if(a==ROUTE) val=r;
    if(a==HR) {
        val=b;
        if(scenario==BRIEF && pulses==1) r=b=4;
    }
    if(a>=SH && a<SH+32) val=s[(a-SH)/2];
    if(a>=HW && a<HW+32) val=h[(a-HW)/2];
    rx[3]=0x36; memcpy(rx+4,&val,2); rx[14]=sum(rx);
    if(scenario==BAD_REPLY) rx[14]++;
    return 0;
}
int main(void) {
    assert(!allowed(HW,1,0) && !allowed(HR,1,0) && !allowed(SH+1,1,0));
    assert(!allowed(COEF,1,2048) && !allowed(UPDATE,1,0) && !allowed(ROUTE,1,1));
    assert(!allowed(0,0,0) && !allowed(0,1,0));
    reset(NORMAL); assert(run(4)==0 && !writes && !pulses);
    assert(!allowed(ROUTE,1,0) && !allowed(UPDATE,1,257));
    reset(NORMAL); assert(run(0)==0 && !writes);
    reset(NORMAL); assert(run(1)==0 && pulses==2 && writes==4);
    reset(NORMAL); assert(run(2)==0 && pulses==8 && r==4 && b==4 && s[0]==16 && !s[4]);
    for(int i=BAD_REPLY;i<=PLUGIN;i++) { reset(i); assert(run(2)==1 && !writes); }
    int recover[]={REBUILD,REPACK,CANCEL};
    for(size_t i=0;i<COUNT(recover);i++) {
        reset(recover[i]); assert(run(2)==1 && r==4 && b==4 && s[0]==16 && !s[4]);
    }
    for(int i=STUCK;i<=BAD_RESTORE;i++) { reset(i); assert(run(2)==2); }
    reset(CUT); assert(run(2)==2 && writes==1);
    reset(BRIEF); assert(run(3)==0 && zeroes==1 && returns>0 && pulses==2 && writes==4 && b==4 && r==4);
    reset(REBUILD); assert(run(3)==0 && zeroes==0 && writes==4 && b==4 && r==4);
    reset(NORMAL); assert(run(3)==0 && zeroes>0 && returns==0 && writes==4 && b==4 && r==4);
    reset(CUT); assert(run(3)==2 && writes==1);
    reset(PLUGIN); assert(run(3)==1 && !writes);
    reset(NATIVE_OK); assert(run(5)==0 && !param && compact==1 && !ca && !cb && pulses==4);
    assert(!allowed(HR,1,0) && !allowed(SELECTOR,1,0) && !allowed(ROUTE,1,0));
    reset(FORCED); assert(run(5)==1 && !param && compact==1 && pulses==3);
    reset(IGNORED); assert(run(5)==1 && !param && compact==1 && pulses==2);
    reset(DIRTY); assert(run(5)==1 && !writes);
    reset(CUT); assert(run(5)==2 && writes==1);
    reset(NATIVE_OK); assert(run(6)==0 && !late && b==4 && pulses==4);
    assert(!allowed(LATE,1,1) && !allowed(COMPACT,1,0) && !allowed(HR,1,8));
    reset(NATIVE_OK); assert(run(7)==0 && !late && !ca && !cb && !param && b==4);
    assert(!allowed(CA,1,224));
    reset(NATIVE_OK); assert(run(8)==0 && !late && !ca && !cb && !param && b==4);
    assert(!allowed(CA,1,225) && !allowed(CB,1,32));
    reset(NATIVE_OK); assert(run(9)==1 && !writes);
    reset(VLOG); assert(run(8)==1 && !writes);
    reset(VLOG); assert(run(10)==0 && !writes);
    reset(VLOG); assert(run(9)==0 && !late && !ca && !cb && !param && b==4);
    reset(VLOG); assert(run(11)==1 && !writes);
    reset(REC); assert(run(9)==1 && !writes);
    reset(REC); assert(run(11)==0 && pulses==5 && !late && !ca && !cb && !param && b==4);
    reset(EARLY); assert(run(11)==1 && !late && !ca && !cb && !param && b==4);
    reset(IGNORED); assert(run(6)==1 && !late && b==4);
    reset(DIRTY); assert(run(7)==1 && !writes);
    reset(CUT); assert(run(6)==2 && writes==1);
    puts("PASS: simulated service frames, refusal, restoration, interrupted transfer");
}
