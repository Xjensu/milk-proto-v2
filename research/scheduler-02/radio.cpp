// Broadcast lab, C++17. Loss at the symbol boundary, not at the object boundary.
// All methods see the same exogenous data-attempt and feedback-round tapes.
#include <algorithm>
#include <array>
#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <iostream>
#include <numeric>
#include <random>
#include <vector>
using namespace std;
constexpr int N=8, MAXK=128, ALL=255, LIMIT=255, POLLS=80;
int bits(unsigned mask){return __builtin_popcount(mask);}
struct Tape {
    int data[LIMIT], feedback[POLLS];
    Tape(unsigned seed,double p,double rho,double burst,double drop){
        // unit interval from the same PRNG words across platforms.
        mt19937 gen(seed); auto u=[&](){return gen()/4294967296.;};
        for(int t=0;t<LIMIT;t++){
            bool keep=u()<burst, common=u()<rho, pass=u()>=p; int m=0;
            for(int i=0;i<N;i++){
                bool ok=u()>=p;
                if(common ? pass:ok) m|=1<<i;
            }
            data[t]=(t&&keep)?data[t-1]:m;
        }
        for(int t=0;t<POLLS;t++){
            int m=0; for(int i=0;i<N;i++)if(u()>=drop)m|=1<<i;
            feedback[t]=m;
        }
    }
};
struct Record {
    int sent=0, rounds=0, active=0, paired=0, first=0, last=0, ok=0;
};
struct Sim {
    const Tape &t;
    int k;
    Record rec;
    array<int,MAXK> need{},view{};
    array<int,N> deficit{},known{};
    int valid=0, reported=0, total_seen=0, total_miss=0;
    Sim(const Tape &t,int k):t(t),k(k){
        assert(0<k&&k<=MAXK);
        deficit.fill(k); known.fill(k);
        for(int j=0;j<k;j++){
            int m=t.data[rec.sent++]; need[j]=ALL^m;
            for(int i=0;i<N;i++) deficit[i]-=(m>>i)&1;
        }
        finish();
    }
    void finish(){
        auto mm=minmax_element(deficit.begin(),deficit.end());
        assert(*mm.first>=0);
        if(!*mm.first&&!rec.first)rec.first=rec.sent;
        if(!*mm.second&&!rec.last)rec.last=rec.sent;
    }
    bool poll(){
        int m=t.feedback[rec.rounds++] & ~reported;
        rec.active+=N-bits(reported);
        for(int i=0;i<N;i++) if((m>>i)&1){
            if(!((valid>>i)&1)){
                total_seen+=k; total_miss+=deficit[i];
            }
            known[i]=deficit[i];
            if(!known[i])reported|=1<<i;
        }
        valid|=m;
        for(int j=0;j<k;j++)view[j]=(view[j]&~m)|(need[j]&m);
        rec.ok=reported==ALL;
        return rec.ok;
    }
    // Snapshot error here is a missed ACK, never silent cache eviction.
    // A stale bitmap is an overestimate of missing symbols after first sync.
    void selective(bool code,int batch){
        auto tmp=view;
        for(int r=0;r<batch && rec.sent<LIMIT;r++){
            int a=0,b=-1;
            for(int j=1;j<k;j++)if(bits(tmp[j])>bits(tmp[a]))a=j;
            if(!tmp[a])break;
            if(code) {
                int best=bits(tmp[a]);
                // Work on nonempty columns. A pair is safe if no deficit overlaps.
                for(int i=0;i<k&&best<N;i++)if(tmp[i])
                    for(int j=i+1;j<k;j++)if(tmp[j]&&!(tmp[j]&tmp[i])){
                        int benefit=bits(tmp[i]|tmp[j]);
                        if(benefit>best){best=benefit;a=i;b=j;}
                    }
            }
            int mask=t.data[rec.sent++];
            if(b>=0){rec.paired++;assert(!(need[a]&need[b]));}
            for(int j:{a,b})if(j>=0){
                int fixed=mask&need[j];
                for(int m=fixed;m;m&=m-1)deficit[__builtin_ctz(m)]--;
                need[j]&=~mask;
                tmp[j]=0;
            }
            finish();
        }
    }
    void parity(int count){
        // Systematic (255,k) MDS. Every fresh parity adds a degree of
        // freedom at an unfinished receiver; bounded to 255 encoded symbols.
        for(int j=0;j<count&&rec.sent<LIMIT;j++){
            int m=t.data[rec.sent++];
            for(int i=0;i<N;i++)if(deficit[i]&&((m>>i)&1))deficit[i]--;
            finish();
        }
    }
    Record solve(int mode){
        while(rec.rounds<POLLS){
            if(poll())break;
            if(valid!=ALL || rec.sent==LIMIT)continue;
            int d=*max_element(known.begin(),known.end());
            if(mode<=3)selective(mode%2,mode<2?1:MAXK);
            else if(mode==4)parity(d);
            else if(mode==5)parity(1);
            else {
                double p=clamp((total_miss+1.)/(total_seen+2.),0.0,.60);
                // Additional margin designed for a feedback cost of ~2 symbols.
                // Estimate once from source erasures, never from the future.
                int extra=floor(d*p/(1.-p)+.5);
                parity(d+extra+(mode==7));
            }
        }
        return rec;
    }
};
int main(int argc,char**argv){
    int runs=argc>1?atoi(argv[1]):400;
    int offset=argc>2?atoi(argv[2]):81000;
    const char* names[]={"repeat1","xor1","repeat","xor","mds","mds1","estimate","plus"};
    cout<<"kind,k,p,rho,beta,ackloss,seed,method,data,polls,replies,pairs,first,last,ok\n";
    int c=0;
    for(int k:{16,64,128})for(double p:{.02,.10,.25})for(double ack:{0.,.10})
    for(auto v:vector<pair<double,double>>{{0,0},{.5,0},{1,0},{0,.75},{.5,.75}}){
        auto [rho,beta]=v;
        for(int s=0;s<runs;s++){
            int seed=offset+10000*c+s;
            Tape tape(seed,p,rho,beta,ack);
            for(int mode=0;mode<8;mode++){
                Record r=Sim(tape,k).solve(mode);
                cout<<c<<','<<k<<','<<p<<','<<rho<<','<<beta<<','<<ack<<','<<seed<<','
                    <<names[mode]<<','<<r.sent<<','<<r.rounds<<','<<r.active<<','<<r.paired
                    <<','<<r.first<<','<<r.last<<','<<r.ok<<'\n';
            }
        }
        ++c;
    }
}
