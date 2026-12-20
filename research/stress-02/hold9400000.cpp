#define MMP_CHAIN_LIBRARY
// Homogeneous transit sweep with independent seeds. Reuse the 4-edge
// simulator by starting at the first active edge. Each hop has 4 slots.
#include "chain.cpp"
double sweep(vector<double> const& last,int hops,double rate){
    int first=4-hops;
    int done[4]={};double ends[4]={},now=0;
    while(done[3]<(int)last.size()){
        double next=1e100;
        for(int i=3;i>=first;--i){
            if(ends[i] || done[i]==(int)last.size())continue;
            if(i>first && (done[i-1]<=done[i] || ends[i-1]))continue;
            if(i<3 && (done[i]-done[i+1]>=4 || ends[i+1]))continue;
            ends[i]=now+(i==3?last[done[i]]:min(K,97657-done[i]*K)*12./rate);
        }
        for(double e:ends)if(e)next=min(next,e);
        assert(next>now && next<1e90);now=next;
        for(int i=first;i<4;i++)if(ends[i] && ends[i]<now+1e-8){ends[i]=0;++done[i];}
    }
    return now;
}
int main(){
    static Lookup table(prior);
    cout<<"seed,hops,rate,mds_s,hybrid_s\n"<<setprecision(13);
    for(int seed=9400000;seed<9400100;seed++){
        mt19937 rng(seed);vector<double> a,b;
        for(int rem=97657;rem>0;rem-=K){
            Tape t;t.generate(rng,prior,0.3,0.65);
            Outcome results[P]{};
            execute(t,table,min(K,rem),.25,2.,results);
            a.push_back(results[1].cost);b.push_back(results[5].cost);
        }
        for(int hops:{2,3,4})for(int rate:{3,4,5,6,7,8,9,10,11,12,14,16,18,20,24,32,48}){
            double x=sweep(a,hops,rate),y=sweep(b,hops,rate);
            if(hops==4){
                array<double,3> r{double(rate),double(rate),double(rate)};
                assert(abs(x-chain(a,4,1,r,100).time)<1e-6);
                assert(abs(y-chain(b,4,1,r,100).time)<1e-6);
            }
            if(hops==2)assert(abs(x-97657*12./rate-accumulate(a.begin(),a.end(),0.))<1e-5);
            cout<<seed<<','<<hops<<','<<rate<<','<<x*8192/12e6<<','<<y*8192/12e6<<'\n';
        }
    }
}
