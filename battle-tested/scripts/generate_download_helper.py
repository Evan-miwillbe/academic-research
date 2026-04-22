import sys
dois = [line.strip() for line in open('dois_remaining.txt') if line.strip()]
html = '<!DOCTYPE html><html><head><meta charset="UTF-8"><title>Download Helper</title></head><body><h1>Papers (' + str(len(dois)) + ')</h1>'
for i, doi in enumerate(dois, 1):
    html += f'<p>{i}. <a href="https://doi.org/{doi}" target="_blank">{doi}</a> | <a href="https://sci-hub.se/{doi}" target="_blank">Sci-Hub</a></p>'
html += '</body></html>'
open('download_helper.html', 'w', encoding='utf-8').write(html)
print('OK')
