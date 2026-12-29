// DC-S5 MC801 2.9, Movie standby or explicit V-Log recording test. Standalone adaptation of pp1_linear_probe.
// Fixed service-mode readings and a bounded ISP shadow trial. No code or MMIO writes.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <signal.h>
#include <unistd.h>
#include <time.h>

#ifndef SIM
void *a14_usb_open(char *, size_t);
void a14_usb_close(void *);
int a14_usb_exchange(void *,const uint8_t *,uint8_t *,uint8_t *,char *,size_t);
static void *link_handle;
static void wait_ms(unsigned n) { usleep(n*1000); }
#else
static void wait_ms(unsigned n);
#endif

static volatile sig_atomic_t stop;
static void interrupt(int sig) { stop = sig; }
static int failed,read_only,native,paired_mode;
enum { LATE=0x06318966 };
enum { PARAM=0x0630C1D8, CA=PARAM+6, CB=PARAM+30 };
enum { SELECTOR=0x0631882C, CAL=0x08B443DE, ACTIVE=0x08C5208A,
       COMPACT=0x08C4EF5E, REQUEST=0x090E4A7C };
enum { SH=0x08AB315C, HW=0x7B1980AC, ROUTE=0x08AB3230, HR=0x7B1983B4,
       UPDATE=0x08C4F94C, COEF=SH+8, STYLE=0x08CC185A };
typedef struct { uint32_t addr; uint16_t value; } Field;
static const Field identity[] = {
    {0x8647F5DC,0x434D},{0x8647F5DE,0x3038},{0x8647F5E0,0x31},
    {0x866B493A,0x2801},{0x866B493E,0xB2E0},
    // Refuse occupied FRONT/BACK and the former LIMATCAL configuration.
    {0x86595E24,0xE92D},{0x86595E26,0x4FF0},{0x865147C0,0xF7F6},
    {0x865147C2,0xFEFC},{0x86595CC0,0x7F03}
};
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
static int allowed(uint32_t a, int writing, uint16_t v) {
    if (a & 1) return 0;
    if (writing && read_only) return 0;
    if (paired_mode) {
        if(writing && a==COMPACT) return 0;
        if(a==LATE) return !writing || v==0 || v==8 || v==12;
        if(!writing && (a==HR-8 || a==HR-6)) return 1;
    }
    if (writing && native) return (a==PARAM && v<=1) || (a==COMPACT && v<=1) ||
        ((a==CA || a==CB) && (v==0 || v==(paired_mode==2?224:32))) || (a==UPDATE && v==257);
    if (native && a>=PARAM && a<=PARAM+0x38) return 1;
    if (writing) return (a==ROUTE && (v==4 || v==0)) ||
        (a==SH && (v==16 || v==17)) ||
        (a==COEF && (v==0 || v==32 || v==(uint16_t)-32)) ||
        (a==UPDATE && v==0x101);
    for(size_t i=0;i<COUNT(identity);i++) if(a==identity[i].addr) return 1;
    if((native || read_only) && (a==SELECTOR || a==CAL || a==ACTIVE || a==COMPACT ||
                     a==REQUEST || a==REQUEST+2)) return 1;
    return (a>=SH && a<SH+32) || (a>=HW && a<HW+32) ||
        a==ROUTE || a==ROUTE+2 || a==HR || a==HR+2 || a==UPDATE ||
        a==STYLE || a==0x08CC1820 || a==0x08AA0CA6 || a==0x08A9D78E ||
        a==0x0B3C9510 || a==0x0B3C9512;
}

#ifdef SIM
static void *link_handle;
static int a14_usb_exchange(void *,const uint8_t *,uint8_t *,uint8_t *,char *,size_t);
#endif
static uint8_t sum(const uint8_t *p) {
    uint8_t s=0;
    for(int i=1;i<14;i++) s+=p[i];
    return s;
}
static int transfer(uint32_t a,int writing,uint16_t *v) {
    uint8_t tx[16]={8,0,255,writing?0x9C:0x9B},rx[16]={0},kind=0;
    char error[256]={0};
    for(int k=0;k<4;k++) tx[4+k]=(uint8_t)(a>>(8*k));
    if(writing) { tx[8]=(uint8_t)*v; tx[9]=*v>>8; }
    tx[14]=sum(tx);
    if(a14_usb_exchange(link_handle,tx,&kind,rx,error,sizeof error)) {
        fprintf(stderr,"USB stopped: %s\n",error); return 0;
    }
    if((kind!=8 && !(writing && kind==1)) || rx[15] || sum(rx)!=rx[14] ||
        (!writing && rx[3]!=0x36)) return 0;
    if(!writing) *v=rx[4] | (rx[5]<<8);
    return 1;
}

static int io(uint32_t a,int writing,uint16_t *v) {
    if(failed || !allowed(a,writing,*v) || !transfer(a,writing,v)) {
        failed=1; return 0;
    }
    return 1;
}
static unsigned get(uint32_t a) {
    uint16_t v=0;
    return io(a,0,&v)?v:65536;
}
static int put(uint32_t a,uint16_t v) { return io(a,1,&v); }
static int recording_trial;
static unsigned rec_byte;
static int trial_state(unsigned style) {
    if(recording_trial)
        return style==10 && (get(STYLE)&255)==10 && (get(0x08CC1820)&255)==0x12 &&
            (get(0x08AA0CA6)>>8)!=2 && get(0x0B3C9512)==0 && get(0x0B3C9510)==3 &&
            (get(0x08A9D78E)>>8)==rec_byte && !failed;
    return (style==9 || style==10) && (get(STYLE)&255)==style &&
        (get(0x08CC1820)&255)==0x12 && (get(0x08AA0CA6)>>8)!=2 &&
        (get(0x08A9D78E)>>8)==0 && get(0x0B3C9512)==0 &&
        get(0x0B3C9510)!=3 && !failed;
}
static int identify(void) {
    for(size_t i=0;i<COUNT(identity);i++)
        if(get(identity[i].addr)!=identity[i].value) return 0;
    return !failed;
}
// One coefficient (index 2). All other coefficients and secondary control must stay zero.
static int inspect(const char *label,unsigned route,unsigned enable,int c) {
    unsigned s=get(ROUTE), h=get(HR), x=get(SH), y=get(HW);
    unsigned sc=get(COEF), hc=get(HW+8);
    int match=s==route && h==route && x==enable && y==enable && sc==(uint16_t)c;
    // A negative can read back with reserved high bits clear. Report raw values.
    int fits=0;
    for(unsigned n=9;n<=16;n++) if(hc==((unsigned)c & ((1u<<n)-1))) fits=1;
    for(unsigned off=2;off<32;off+=2)
        if(off!=8 && (get(SH+off)!=0 || get(HW+off)!=0)) match=0;
    if(get(ROUTE+2) || get(HR+2) || get(ROUTE)!=s || get(HR)!=h ||
        get(SH)!=x || get(HW)!=y || get(COEF)!=sc || get(HW+8)!=hc) match=0;
    if(failed) return 0;
    printf("%-14s RAM/HW bypass %u/%u  control %04x/%04x  c2 %04x/%04x  %s\n",
           label,s,h,x,y,sc,hc,match&&fits?"match":"unexpected");
    return match && fits;
}
static int commit(void) {
    if(get(UPDATE)!=0x100 || !put(UPDATE,0x101)) return 0;
    for(int i=0;i<20;i++) {
        wait_ms(25);
        unsigned v=get(UPDATE);
        if(v==0x100) return 1;
        if(v!=0x101) return 0;
    }
    return 0;
}
static int observe(unsigned style,const char *label,unsigned route,unsigned enable,int c) {
    return trial_state(style) && inspect(label,route,enable,c) && trial_state(style) && !failed;
}
static int phase(unsigned style,const char *label,unsigned enable,int c) {
    if(stop || !trial_state(style) || get(UPDATE)!=0x100) return 0;
    if(get(ROUTE)!=0 || get(SH)!=16 || get(COEF)!=0) return 0;
    if(c && !put(COEF,(uint16_t)c)) return 0;
    if(enable==17 && (!trial_state(style) || stop || !put(SH,17))) return 0;
    if(!commit() || !observe(style,label,0,enable,c)) return 0;
    for(int i=0;i<(enable==17?6:3);i++) {
        wait_ms(250);
        if(stop || !observe(style,label,0,enable,c)) return 0;
    }
    return 1;
}
static int restore(unsigned style,int route_only) {
    if(failed || !trial_state(style) || !identify()) return 0;
    unsigned r=get(ROUTE), x=get(SH), c=get(COEF);
    if((route_only && (x!=16 || c!=0)) || (r!=0 && r!=4) || (x!=16 && x!=17) || !allowed(COEF,1,c) ||
       get(UPDATE)!=0x100 || failed) return 0;
    if(!put(ROUTE,4) || (x!=16 && !put(SH,16)) || (c!=0 && !put(COEF,0)) || !commit()) return 0;
    wait_ms(150);
    if(!observe(style,"restored",4,16,0)) return 0;
    wait_ms(350);
    return observe(style,"rechecked",4,16,0);
}
// One route-only trial. Keep USB reads sequential. Timestamps bound the
// host transactions, not the instant the camera sampled its register.
typedef struct { const char *name; double begin,end; unsigned value; } Event;
static Event events[270];
static unsigned used,zeroes,returns;
static uint64_t origin;
static double elapsed(void) {
    return (clock_gettime_nsec_np(CLOCK_MONOTONIC)-origin)/1e6;
}
static unsigned sample(const char *name,uint32_t field) {
    Event *e=&events[used++];
    e->name=name; e->begin=elapsed(); e->value=get(field); e->end=elapsed();
    if(field==HR && !failed) {
        if(e->value==0) zeroes++;
        if(e->value==4 && zeroes) returns++;
    }
    return e->value;
}
static int timing(unsigned style) {
    if(style!=9 || !observe(style,"preflight",4,16,0) || get(UPDATE)!=256 || stop)
        return 1;
    used=zeroes=returns=0;
    if(!put(ROUTE,0)) return 2;
    origin=clock_gettime_nsec_np(CLOCK_MONOTONIC);
    unsigned first=sample("HW-pre",HR);
    unsigned shadow=sample("RAM-pre",ROUTE);
    double start=elapsed(),ack=-1;
    int sent=!stop && !failed && (first==4 || first==0) && shadow==0 && put(UPDATE,257);
    if(sent) ack=elapsed();
    int ok=sent;
    for(unsigned i=0;ok && !stop && i<128 && elapsed()-ack<120;i++) {
        unsigned v=sample("HW",HR);
        if(v!=0 && v!=4) { ok=0; break; }
        unsigned other=i%2 ? sample("flag",UPDATE) : sample("RAM",ROUTE);
        if(i%2 ? (other!=256 && other!=257) : (other!=0 && other!=4)) ok=0;
    }
    if(sent && !failed) {
        for(int i=0;i<20 && get(UPDATE)==257;i++) wait_ms(25);
    }
    if(!failed && (get(SH)!=16 || get(HW)!=16)) ok=0;
    int restored=restore(style,1);
    printf("ms since RAM ack. Update request %.3f to %.3f ms (sent=%d)\n",start,ack,sent);
    for(unsigned i=0;i<used;i++) {
        Event e=events[i];
        printf("%8.3f %8.3f %-7s %u\n",e.begin,e.end,e.name,e.value);
    }
    printf("Hardware zero samples %u, subsequent fours %u (before restore)\n",zeroes,returns);
    if(!restored) return 2;
    return ok && !stop ? 0:1;
}
#include "native_trial.h"
#include "paired.h"
static int run(int mode) {
    recording_trial=mode==11;
    trial_style=(mode==9 || mode==10 || recording_trial)?10:9;
    paired_mode=(mode==8 || mode==9 || mode==10 || recording_trial) ? 2 : (mode==6 || mode==7);
    native=mode==5 || paired_mode;
    read_only=(mode==10 || mode==4 || mode==0);
    if(!identify()) { puts("Stop. Firmware or runtime check failed."); return 1; }
    unsigned style=get(STYLE)&255;
    if(recording_trial) {
        rec_byte=get(0x08A9D78E)>>8;
        printf("Recording preflight style=%u VCL=%u flag=%u gamma=%04x/%04x\n",
            style,get(0x0B3C9510),rec_byte,get(HR-6),get(HR-8));
        if(style!=10 || !trial_state(10)) return 1;
    }
    for(int i=0;i<(recording_trial?6:2);i++) {
        if(stop || !observe(style,"baseline",4,16,0) || get(UPDATE)!=0x100) {
            puts("Unexpected trial state. No writes."); return 1;
        }
        wait_ms(150);
    }
    if(mode==10) {
        printf("style=%u path=%04x/%04x\n",style,get(HR-6),get(HR-8));
        return !(style==10 && movie_path() && clean_table() && get(LATE)==0 && trace_native("V-Log")==0 && movie_path());
    }
    if(paired_mode) return style==trial_style ? paired(mode>=7):1;
    if(native) return style==9 ? native_trial():1;
    if(mode==4) {
        if(style!=9) { puts("Expected Like709."); return 1; }
        for(int j=0;j<5;++j) {
            if(stop || !trial_state(style)) return 1;
            unsigned sel=get(SELECTOR)&255;
            unsigned cal=get(CAL)&255;
            unsigned active=get(ACTIVE)>>8;
            unsigned compact=get(COMPACT)&255;
            unsigned req=get(REQUEST);
            req|=get(REQUEST+2)<<16;
            unsigned shadow=get(ROUTE);
            unsigned hw=get(HR);
            unsigned control=get(HW);
            if(failed || !trial_state(style) || stop) return 1;
            printf("Like709 %d selector=%02x bit4=%u cal=%u active=%u compact=%u request=%u shadow=%u hw=%u ctrl=%04x\n",
                   j+1,sel,(sel>>4)&1,cal,active,compact,req,shadow,hw,control);
            wait_ms(100);
        }
        return !observe(style,"final",4,16,0);
    }
    if(!mode) { puts("Read-only baseline complete."); return 0; }
    if(mode==3) {
        int result=timing(style);
        if(result==2) fprintf(stderr,"RESTORE UNCONFIRMED. Power down fully and recheck.\n");
        return result;
    }
    const int values[]={0,0,32,-32};
    for(int i=0;i<(mode==1?1:4);i++) {
        if(stop || !observe(style,"preflight",4,16,0) || get(UPDATE)!=0x100 || stop) return 1;
        int ok=put(ROUTE,0) && phase(style,i==0?"route only":i==1?"zero":i==2?"positive":"negative",
                                    i==0?16:17,values[i]);
        if(!restore(style,0)) {
            fprintf(stderr,"RESTORE UNCONFIRMED. Stop. Power down fully, then recheck baseline.\n");
            return 2;
        }
        if(!ok || stop) { puts("Inconclusive. Baseline restored. Stopping."); return 1; }
    }
    puts("Sampled settings held and baseline returned. Pixel response unverified.");
    return 0;
}
#ifndef SIM
int main(int argc,char **argv) {
    int mode=-1;
    if(argc==2) {
        if(!strcmp(argv[1],"--paired-route")) mode=6;
        if(!strcmp(argv[1],"--vlog-recording")) mode=11;
        if(!strcmp(argv[1],"--vlog-long")) mode=9;
        if(!strcmp(argv[1],"vlog-check")) mode=10;
        if(!strcmp(argv[1],"--paired-long")) mode=8;
        if(!strcmp(argv[1],"--paired-colour")) mode=7;
        if(!strcmp(argv[1],"--native")) mode=5;
        if(!strcmp(argv[1],"--timing")) mode=3;
        if(!strcmp(argv[1],"upstream")) mode=4;
        if(!strcmp(argv[1],"status")) mode=0;
        if(!strcmp(argv[1],"--route")) mode=1;
        if(!strcmp(argv[1],"--colour")) mode=2;
    }
    if(mode<0) { puts("No connection. Choose upstream, status, --timing, --route or --colour. Read README.md first."); return 1; }
    setbuf(stdout,NULL);
    signal(SIGINT,interrupt); signal(SIGTERM,interrupt); signal(SIGHUP,interrupt);
    char err[256]={0};
    link_handle=a14_usb_open(err,sizeof err);
    if(!link_handle) { fprintf(stderr,"%s\n",err); return 1; }
    int result=run(mode);
    a14_usb_close(link_handle);
    return result;
}
#endif
