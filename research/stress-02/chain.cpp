// Completion-driven service of FIFO generations. Edges at distance <= radius conflict.
#define main fullfile_main
#include "file.cpp"
#undef main
#include <vector>
#include <iomanip>
struct Result{double time,lb;};
Result chain(vector<double> &last,int depth,int radius, array<double,3> rates,int mb){
    int size=last.size();
    array<int,4> complete{};
    array<double,4> finish{},work{};
    double now=0; int changes=0;
    while(complete[3]<size){
        double next=1.e100;
        for(int i=3;i>=0;i--){
            if(finish[i])continue;
            if(!i&&complete[0]>=size)continue;
            if(i&&complete[i-1]<=complete[i])continue;
            if(i<3&&complete[i]-complete[i+1]>=depth)continue;
            bool ok=true;
            for(int j=max(0,i-radius);j<=min(3,i+radius);j++)if(finish[j])ok=false;
            if(!ok)continue;
            double blocks=min(K,(mb*1000000+1023)/1024-complete[i]*K);
            double t=i==3?last[complete[3]]:blocks*12./rates[i];
            work[i]+=t;finish[i]=now+t;
        }
        for(double t:finish)if(t>0)next=min(t,next);
        assert(next>now&&next<1.e99);
        now=next;
        for(int i=0;i<4;i++)if(finish[i]&&finish[i]<now+1e-8){
            complete[i]++;finish[i]=0;
        }
        assert(++changes<=size*4);
    }
    double lb=0;
    for(int i=0;i+radius<4;i++)lb=max(lb,accumulate(work.begin()+i,work.begin()+i+radius+1,0.));
    assert(now>=lb-1.e-7);
    return{now,lb};
}
#ifndef MMP_CHAIN_LIBRARY
int main(int argc,char**argv){
    int trials=argc>1?atoi(argv[1]):100;
    int mb=100;
    static Lookup table(prior);
    auto inits=vector<array<double,3>>{{24.,24.,24.},{18.,5.,18.},{5.,5.,5.}};
    cout<<"seed,rate0,rate1,rate2,depth,radius,method,time,lb\n";
    cout<<setprecision(12);
    for(int s=0;s<trials;s++){
        int seed=7200000+s;
        mt19937 rng(seed);
        vector<double> ls[5];
        for(int rem=(mb*1000000+1023)/1024;rem>0;rem-=K){
            int k=min(K,rem);
            Tape t;t.generate(rng,prior,0.,0.);
            Outcome results[P]{};
            execute(t,table,k,.25,2.,results);
            ls[0].push_back(results[0].cost);
            ls[1].push_back(results[1].cost);
            ls[2].push_back(results[5].cost);
            int x=k+int(ceil(k/16.));
            int left=0; for(int i=0;i<N;i++)left+=max(0,k-t.prefix[x][i]);
            ls[3].push_back(x+2+.25*left);
            // fair strong pure group baseline: observed max deficit plus 12.5% margin
            int sent=k,rounds=1;
            while(sent<H){
                int d=0;
                for(int i=0;i<N;i++)d=max(d,k-t.prefix[sent][i]);
                if(!d)break;
                sent=min(H,sent+d+int(ceil(.125*d)));rounds++;
            }
            int tail=0;
            for(int i=0;i<N;i++)tail+=max(0,k-t.prefix[sent][i]);
            ls[4].push_back(sent+2*rounds+.25*tail);
        }
        const char *label[]={"individual","mds","hybrid","fixed68","mds_margin"};
        for(auto rates:inits)for(int d:{1,4,32})for(int radius:{1,2,3})for(int j=0;j<5;j++){
            auto z=chain(ls[j],d,radius,rates,mb);
            cout<<seed<<','<<rates[0]<<','<<rates[1]<<','<<rates[2]<<','<<d<<','<<radius<<','<<label[j]<<','<<z.time<<','<<z.lb<<'\n';
        }
    }
}
#endif
