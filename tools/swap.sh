set -e; cd ~/sk-derevyanko.ru; R=~/release-20261228-before-articles; [ ! -e $R ]; rm -rf stage; mkdir stage; tar xzf - -C stage; find stage -type d -exec chmod 755 {} +; find stage -type f -exec chmod 644 {} +
mkdir $R; cp -p news-private/template.html $R/; mv public_html $R/public_html; mv stage/dist public_html; cat stage/dist-private/news-private/template.html > news-private/template.html; rm -rf stage
C=$(curl -s -o /dev/null -w "%{http_code}" -b beget=begetok https://sk-derevyanko.ru/); echo "главная $C"
[ "$C" = 200 ] || { mv public_html $R/failed; mv $R/public_html public_html; echo ОТКАТ; }
