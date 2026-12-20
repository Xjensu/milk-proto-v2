#define NO_ONLINE_CLI
#include "online.cpp"
// Rolling prediction validation with delay. All costs known only at their arrival.
struct Stability{
    Rate seen[17];
    double error=.5;int n=0;
    bool trust(Rate current,int lag){
        if(!lag)return true;
        if(n>=lag){
            const Rate &old=seen[(n-lag)%17];
            double z=0;
            for(int i=0;i<N;i++)z+=pow(log(current[i]/old[i]),2.);
            double mismatch=(z/N>.25*.25);
            error=.975*error+.025*mismatch;
        }
        seen[n++%17]=current;
        return n>=lag+40 && error<.14;
    }
};
struct ReceptionCheck{
    Rate previous{};
    bool have=false;
    double err=0;
    int absent=0;
    bool fresh(){return err<.14;}
    void update(int sent,const Tape& tape){
        if(!sent){
            if(++absent>=8)have=false;
            return;
        }
        double rms=0;
        for(int i=0;i<N;i++){
            double current=double(tape.prefix[sent][i])/sent;
            rms+=pow(previous[i]-current,2.);
            previous[i]=current;
        }
        if(have)err=.975*err+.025*(rms/N>.26*.26);
        have=true;absent=0;
    }
};
int main(int argc,char**argv){
    int samples=argc>1?atoi(argv[1]):400;
    build();
    cout<<"seed,style,change,delay,fixed,online,guarded,ideal,trust,toggles,double_guard,feedbacks\n";
    for(int style=0;style<3;style++)for(double change:{0.,.025,.10,.2,.45,.70})for(int trial=0;trial<samples;trial++){
        int seed=33100000+trial;
        mt19937 rng(seed);
        auto draw=[&](){return rng()/4294967296.;};
        Device agents[4][5];
        int now=trial%5;
        Rate past[17];for(auto &v:past)v.fill(.25);
        Stability monitor[4];ReceptionCheck signals[4];
        int trusted[4]={};
        int g=0;
        for(int remaining=97657;remaining>0;remaining-=K,g++){
            int k=min(K,remaining);
            if(g&&draw()<change)now=(now+1+int(4*draw()))%5;
            Regime actual=state(now);
            if(style==1){
                // unseen cost and erasure perturbations, correlated losses
                for(int i=0;i<N;i++){
                    actual.q[i]=clamp(actual.q[i]-.075+.15*draw(),.30,.998);
                    actual.u[i]=actual.u[i]*(.78+.44*draw());
                }
            }
            if(style==2){
                // Blind spot: multicast quality can drift without any unicast price change.
                actual.u.fill(.215);
                actual.q.fill(now%2?.38:.99);
            }
            Tape tape;tape.generate(rng,actual.q,style==1?.35:0.,style==1?.55:0.);
            for(int i=0;i<N;i++)past[g%17][i]=actual.u[i]*(.90+.2*draw());
            int lags[]={0,1,4,16};
            for(int j=0;j<4;j++){
                int lag=lags[j];
                const Rate &est=past[(g+17-lag)%17];
                bool ok=monitor[j].trust(est,lag);
                trusted[j]+=ok;
                auto &row=agents[j];
                int fixed=int(ceil(k*68./64.));
                int x[5]={fixed,choose(row[1].estimated,est,k,2),
                  ok?choose(row[2].estimated,est,k,2):fixed,choose(actual.q,actual.u,k,2)};
                auto &sig=signals[j];
                x[4]=(ok&&sig.fresh())?choose(row[4].estimated,est,k,2):fixed;
                if(sig.absent>=8 && x[4]==0 && *max_element(est.begin(),est.end())>.13)x[4]=fixed;
                sig.update(x[4],tape);
                for(int p=0;p<5;p++)row[p].play(x[p],actual.u,k,tape,2);
            }
        }
        for(int j=0;j<4;j++){
            int lags[]={0,1,4,16};
            auto &row=agents[j];
            printf("%d,%d,%.3f,%d,%.5f,%.5f,%.5f,%.5f,%d,%d,%.5f,%d\n",seed,style,change,lags[j],
                row[0].cost,row[1].cost,row[2].cost,row[3].cost,trusted[j],row[2].starts,row[4].cost,row[4].updates);
        }
    }
}
