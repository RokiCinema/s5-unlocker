#include "s5p_abi.h"
static const s5p_host_api_t *host;
static const uint16_t glyph[]={0x7b6f,0x2492,0x73e7,0x73cf,0x5bc9,0x79cf,0x79ef,0x7249,0x7bef,0x7bcf,0x6c00,0x7927,0x01c0,0};
static void paint(const s5p_osd_t *s,const s5p_clip_info_t *info){
    (void)info;
    if(!s||!s->fb||!s->live_view_clean||s->pitch<s->w||s->w<260||s->h<24)return;
    s5p_health_t h;
    int ok=host->get_system_health(&h)==0;
    int t=ok?h.cmos_temp_c10:-999;
    unsigned digits[5]={13,13,13,10,11};
    if(t>=-400 && t<=1250){
        unsigned v=(unsigned)(t<0?-t:t)+5, n=0;
        while(v>=10){v-=10;n++;}
        unsigned i=2;
        do{unsigned q=0;while(n>=10){n-=10;q++;}digits[i]=n;n=q;if(!i)break;i--;}while(n);
        if(t<0)digits[i]=12;
    }else ok=0;
    for(unsigned y=0;y<14;y++)for(unsigned x=0;x<42;x++){
        unsigned bit=0;
        if(y>=2&&y<12&&x>=2){
            unsigned u=x-2;
            if((u&7)<6)bit=(glyph[digits[u>>3]]>>(14-3*((y-2)>>1)-((u&7)>>1)))&1;
        }
        s->fb[(y+7)*s->pitch+s->w/2-21+x]=ok?(uint8_t)(1+bit):0;
    }
}
int s5p_plugin_init(const s5p_host_api_t *api,s5p_hooks_t *h){
    if(!h||!api||api->abi_ver!=S5P_ABI_VER||api->api_minor<1||!api->get_system_health)return S5P_ERR_BAD_ABI;
    host=api;h->on_osd_paint=paint;return 0;
}
