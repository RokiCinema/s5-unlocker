// One bounded Like709 native calibration trial, with verified all-zero defaults.
static int clean_table(void) {
    for(unsigned a=PARAM;a<=PARAM+0x38;a+=2) if(get(a)!=0) return 0;
    return !failed;
}
static unsigned trial_style=9;
static int stable(void) {
    return trial_state(trial_style) && (get(SELECTOR)&255)==16 && get(UPDATE)==256 && !failed;
}
static int trace_native(const char *tag) {
    unsigned param=get(PARAM), cal=get(CAL)&255, active=get(ACTIVE)>>8;
    unsigned compact=get(COMPACT), req=get(REQUEST), sr=get(ROUTE), hr=get(HR);
    unsigned x=get(SH),y=get(HW),sc=get(COEF),hc=get(HW+8);
    if(failed || !stable() || get(REQUEST+2)!=0) return -1;
    printf("%s input=%u built=%u active=%u compact=%u request=%u RAM/HW=%u/%u enable=%04x/%04x c2=%04x/%04x\n",
           tag,param,cal,active,compact,req,sr,hr,x,y,sc,hc);
    if(!param && !cal && !active && compact==1 && req==1 && sr==4 && hr==4 &&
       x==16 && y==16 && !sc && !hc) return 0;
    // Like709 native-01: the intermediate byte stayed zero while both
    // the active descriptor and hardware enable changed. Log it separately.
    if(param==1 && cal<=1 && active==1 && x==17 && y==17) {
        if(compact==1 && req==1 && sr==4 && hr==4 && !sc && !hc) return 1;
        if(!compact && !req && !sr && !hr) return 2;
    }
    return -1;
}
static int native_trial(void) {
    if(!stable() || !clean_table() || trace_native("before")!=0 ||
       !observe(9,"preflight",4,16,0) || !stable() || stop) {
        puts("Unexpected initial configuration. No writes."); return 1;
    }
    int compact_changed=0, colour=0, result=1;
    if(!put(PARAM,1) || !commit()) goto cleanup;
    wait_ms(100);
    int a=trace_native("native");
    wait_ms(250);
    int b=trace_native("native");
    if(stop || a!=b || b<1) goto cleanup;
    if(b==1) {
        if(!observe(9,"still skipped",4,17,0) || !stable() || get(COMPACT)!=1 || stop) goto cleanup;
        compact_changed=1;
        if(!put(COMPACT,0) || !commit()) goto cleanup;
    }
    for(int k=0;k<3;k++) {
        wait_ms(100);
        int state=trace_native("routing");
        if(state!=2 || stop || !observe(9,"zero",0,17,0)) goto cleanup;
    }
    if(!stable() || get(CA)!=0 || get(CB)!=0 || stop) goto cleanup;
    colour=1;
    if(!put(CA,32) || !put(CB,32) || !commit()) goto cleanup;
    for(int i=0;i<5;i++) {
        wait_ms(250);
        if(stop || trace_native("colour")!=2 || !observe(9,"colour",0,17,32)) goto cleanup;
    }
    result=0;
cleanup:
    if(!stable() || !identify() || get(PARAM)>1 || !put(PARAM,0)) goto uncertain;
    if(compact_changed && (get(COMPACT)>1 || !put(COMPACT,1))) goto uncertain;
    if(colour && (!put(CA,0) || !put(CB,0))) goto uncertain;
    if(!commit()) goto uncertain;
    for(int k=0;k<2;k++) {
        wait_ms(k?350:200);
        if(!clean_table() || trace_native("restore")!=0 || !observe(9,"baseline",4,16,0)) goto uncertain;
    }
    puts(result?"Stopped before sustained colour. Restored twice.":"Colour settings held. Restored twice. Pixel effect unverified.");
    return result;
uncertain:
    fprintf(stderr,"RESTORE UNCONFIRMED. Stop and fully power down.\n");
    return 2;
}
