import shutil, py_compile
src_app = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\va_app_working.py'
dst_app = r'M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7\app.py'
src_html = r'C:\Users\skylerdt\Documents\Default Project\50-OPS\visual-archive\va_index_working.html'
dst_html = r'M:\WNE\.VISUAL ARCHIVE\WNE_Visual_Archive_v2.7\WNE_Visual_Archive_v2.7\static\index.html'
py_compile.compile(src_app, doraise=True)
print('app compiles ok')
shutil.copy2(src_app, dst_app)
print('app deployed')
shutil.copy2(src_html, dst_html)
print('html deployed')
