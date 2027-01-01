#!/bin/bash
set -eu
out="$PWD/smartbus-ai/docs/SmartBus-live.mp4"
cd /tmp/live
for file in *.png; do
  echo "file '$file'"
  echo "duration 3"
done >shots.txt
echo "file 'z-notification.png'" >>shots.txt
ffmpeg -loglevel error -f concat -safe 0 -i shots.txt -vf "fps=24,scale=540:1200,pad=1080:1280:500:40:color=0x0b2146,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:text='SmartBus':x=36:y=84:fontsize=55:fontcolor=white,drawtext=text='CHENNAI   /   MTC':x=40:y=164:fontsize=27:fontcolor=0x9dc9ff,drawtext=text='Real GPS reports':x=38:y=426:fontsize=44:fontcolor=0xffce57,drawtext=text='Watch the yellow bus':x=40:y=510:fontsize=32:fontcolor=white,drawtext=text='on the map and timeline.':x=40:y=555:fontsize=32:fontcolor=white,drawtext=text='Times shown in IST':x=40:y=664:fontsize=29:fontcolor=0x9dc9ff,drawtext=text='Waiting time shortened':x=40:y=708:fontsize=29:fontcolor=0x9dc9ff,drawtext=text='Android 15 recording':x=40:y=1100:fontsize=29:fontcolor=white,drawtext=text='Live bus data from MTC':x=40:y=1160:fontsize=26:fontcolor=0x9dc9ff,drawtext=text='via reclaim.city':x=40:y=1200:fontsize=26:fontcolor=0x9dc9ff" -c:v libx264 -threads 3 -crf 17 -pix_fmt yuv420p -movflags +faststart "$out"
