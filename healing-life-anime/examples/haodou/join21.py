# 第21镜免费剪辑：全景 0～4 秒 + 推近小禾、阿圆和小狗 5.2～8 秒（跳过中间没动静的一段）。声音用配好声的试片。→ 好豆/video/21修.mp4
import subprocess
fc=("[0:v]trim=0:4,setpts=PTS-STARTPTS[a];[0:v]trim=5.2:8,setpts=PTS-STARTPTS,crop=1060:596:118:88,scale=1280:720:flags=lanczos,unsharp=5:5:0.6,setsar=1[b];[a]setsar=1[a1];[a1][b]concat=n=2:v=1[v];"
    "[0:a]atrim=0:4.05,asetpts=PTS-STARTPTS[c];[0:a]atrim=5.15:8,asetpts=PTS-STARTPTS[d];[c][d]acrossfade=d=0.1[s]")
subprocess.run(['ffmpeg','-v','error','-y','-i','out/吃豆试片.mp4','-filter_complex',fc,'-map','[v]','-map','[s]','-c:v','libx264','-crf','14','-pix_fmt','yuv420p','-c:a','aac','-b:a','256k','好豆/video/21修.mp4'],check=True)
