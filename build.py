# index.html + lib + textures -> 북극진동_한파_인터랙션.html (파일 하나로 열림)
import base64,os
d=os.path.dirname(os.path.abspath(__file__))
s=open(os.path.join(d,'index.html'),encoding='utf-8').read()
three=open(os.path.join(d,'lib','three.min.js'),encoding='utf-8').read()
def uri(f):
    m='image/png' if f.endswith('.png') else 'image/jpeg'
    return 'data:%s;base64,%s'%(m,base64.b64encode(open(os.path.join(d,'textures',f),'rb').read()).decode())
tex="window.__TEX__={day:'%s',spec:'%s',norm:'%s',night:'%s',cloud:'%s'};"%(uri('earth_atmos_2048.jpg'),uri('earth_specular_2048.jpg'),uri('earth_normal_2048.jpg'),uri('earth_lights_2048.png'),uri('earth_clouds_1024.png'))
s=s.replace('<script src="lib/three.min.js"></script>','<script>'+tex+'</script>\n<script>'+three+'</script>')
open(os.path.join(d,'북극진동_한파_인터랙션.html'),'w',encoding='utf-8').write(s)
print(len(s)//1024,'KB')
