// Compare two ISP routing states through the camera's existing RAM override.
// Only for the verified Movie gamma path. Hardware registers are read only.
static int movie_path(void) {
    return stable() && get(HR-8)==0x1100 && get(HR-6)==1 && get(HR+2)==0;
}
static int pair_read(const char *tag,unsigned target,unsigned enable,unsigned coeff,int count) {
    for(int n=0;n<count;n++) {
        wait_ms(n?180:75);
        if(stop || !movie_path()) return 0;
        unsigned over=get(LATE), s=get(ROUTE), h=get(HR), local=get(HW), x=get(COEF), y=get(HW+8);
        unsigned active=get(ACTIVE)>>8, compact=get(COMPACT), req=get(REQUEST);
        printf("%s override=%u compact=%u request=%u RAM/HW=%u/%u active=%u ctrl=%04x c2=%u/%u\n",
               tag,over,compact,req,s,h,active,local,x,y);
        if(failed || over!=target || s!=4 || h!=target || compact!=1 || req!=1 ||
           active!=enable || local!=16+enable || get(SH)!=local || x!=coeff || y!=coeff ||
           get(PARAM)!=enable || get(CA)!=coeff || get(CB)!=coeff ||
           get(HW+28)!=0 || get(HW+30)!=0 || get(HR)!=target || !movie_path()) return 0;
    }
    return !stop;
}
static int late_set(unsigned value) {
    return !stop && movie_path() && put(LATE,value) && get(LATE)==value && commit();
}
static int paired(int colour) {
    if(!movie_path() || !clean_table() || get(LATE)!=0 || trace_native("initial")!=0 ||
       !observe(trial_style,"paired check",4,16,0) || !movie_path() || stop) return 1;
    int result=1, touched=0;
    if(recording_trial) {
        // Stage under bypass. Only the LIMAT bit changes between matched controls.
        if(!late_set(12) || !pair_read("control",12,0,0,2) || !clean_table() || stop) goto cleanup;
        touched=1;
        if(!movie_path() || !put(PARAM,1) || !put(CA,224) || !put(CB,224) ||
           !commit() || !pair_read("A",12,1,224,23)) goto cleanup;
        if(!late_set(8) || !pair_read("B",8,1,224,46)) goto cleanup;
        if(!late_set(12) || !pair_read("A again",12,1,224,23)) goto cleanup;
        result=0;
        goto cleanup;
    }
    if(!late_set(12) || !pair_read("control",12,0,0,2)) goto cleanup;
    if(!late_set(8) || !pair_read("route only",8,0,0,4)) goto cleanup;
    if(!late_set(12) || !pair_read("reversed",12,0,0,2)) goto cleanup;
    if(colour) {
        touched=1;
        if(!clean_table() || stop || !put(PARAM,1) || !commit() ||
           !pair_read("idle",12,1,0,2)) goto cleanup;
        if(!late_set(8) || !pair_read("zero",8,1,0,3)) goto cleanup;
        if(!late_set(12) || !pair_read("off",12,1,0,2)) goto cleanup;
        const unsigned k=paired_mode==2?224:32;
        if(!put(CA,k) || !put(CB,k) || !commit() || !pair_read("A",12,1,k,paired_mode==2?10:4)) goto cleanup;
        if(!late_set(8) || !pair_read("B",8,1,k,paired_mode==2?46:8)) goto cleanup;
        if(!late_set(12) || !pair_read("A again",12,1,k,paired_mode==2?10:4)) goto cleanup;
    }
    result=0;
cleanup:
    if(recording_trial && !trial_state(10) && !failed) {
        // Early manual stop. Only restore once the recorder has fully closed.
        result=1;
        recording_trial=0;
        int idle=0;
        for(int i=0;i<40 && !failed && idle<4;i++) {
            wait_ms(250);
            if(movie_path() && get(0x0B3C9510)==0) idle++; else idle=0;
        }
        if(idle<4) goto uncertain;
    }
    if(!stable() || !identify()) goto uncertain;
    unsigned old=get(LATE);
    if(old!=0 && old!=8 && old!=12) goto uncertain;
    if(!put(LATE,0)) goto uncertain;
    if(touched && (!put(PARAM,0) || !put(CA,0) || !put(CB,0))) goto uncertain;
    if(!commit()) goto uncertain;
    for(int i=0;i<2;i++) {
        wait_ms(i?350:180);
        if(!movie_path() || get(LATE)!=0 || !clean_table() || trace_native("restore")!=0 ||
           !observe(trial_style,"baseline",4,16,0)) goto uncertain;
    }
    puts(result?"Trial stopped, baseline restored twice.":"Paired register test passed, restored twice. Pixel effect unverified.");
    return result;
uncertain:
    fprintf(stderr,"RESTORE UNCONFIRMED. Stop recording normally, wait for card activity to finish, then fully power down.\n"); return 2;
}
