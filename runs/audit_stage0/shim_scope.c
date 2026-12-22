#include <stdio.h>
#include <sys/time.h>
#include <time.h>
int main(void){struct timeval v;struct timespec r,m;gettimeofday(&v,0);clock_gettime(CLOCK_REALTIME,&r);clock_gettime(CLOCK_MONOTONIC,&m);
printf("time()=%ld gettimeofday=%ld realtime=%ld monotonic=%ld\n",time(0),(long)v.tv_sec,r.tv_sec,m.tv_sec);}
