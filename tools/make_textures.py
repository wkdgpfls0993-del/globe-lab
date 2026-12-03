# 지구 질감 이미지를 JS 파일(data URI)로 묶는다. file:// 로 열어도 WebGL에서 쓸 수 있게 하기 위함.
import base64, os, sys
src = sys.argv[1]  # 질감 이미지 폴더
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'textures.js')
files = {'day':'earth_atmos_2048.jpg','spec':'earth_specular_2048.jpg','norm':'earth_normal_2048.jpg','night':'earth_lights_2048.png','cloud':'earth_clouds_1024.png'}
parts = []
for k, f in files.items():
    m = 'image/png' if f.endswith('.png') else 'image/jpeg'
    parts.append("%s:'data:%s;base64,%s'" % (k, m, base64.b64encode(open(os.path.join(src, f), 'rb').read()).decode()))
open(out, 'w', encoding='utf-8').write('/* three.js 예제 지구 질감(MIT). NASA Blue Marble 기반 */\nwindow.__TEX__={' + ',\n'.join(parts) + '};\n')
print('ok', os.path.getsize(out)//1024, 'KB')
