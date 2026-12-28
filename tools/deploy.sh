# bash deploy.sh <имя-копии>
cd "$(dirname "$0")/.." && python3 src/build.py --env production && python3 tests/check.py --env production || exit 1
sed "s/release-20261228-before-articles/$1/" tools/swap.sh | ssh vps 'umask 077; cat > /root/up.sh'
tar czf - --exclude=.nojekyll dist dist-private | ssh vps '/root/spr.sh "$(cat /root/up.sh)"; rm -f /root/up.sh'
python3 tools/crawl.py
