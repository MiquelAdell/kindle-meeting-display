#!/bin/sh
# Runs on the Kindle from cron, every minute. Every 5 minutes it fetches the picture
# and shows it if it changed or if the screen shows something else. In between, it only
# repairs the top strip, where the Kindle's own status bar appears (e.g. on charging).
# Partial refreshes do not flash but leave traces: up to 6 in a row look clean, except
# where the grey desktop was covered. So a full one (flash) only after 6, or if something
# covered more than the top strip (e.g. Home). Log: /tmp/display/draws
# To pause: touch /var/local/display/OFF   To resume: rm /var/local/display/OFF
D=/var/local/display
T=/tmp/display
[ -f $D/OFF ] && exit 0
mkdir -p $T
bar() { dd if=/dev/fb0 bs=600 count=60 2>/dev/null | md5sum; }
rest() { dd if=/dev/fb0 bs=600 skip=60 count=740 2>/dev/null | md5sum; }
below_ok() { [ -s $T/rest ] && [ "$(rest)" = "$(cat $T/rest)" ]; }
untouched() { [ -s $T/rest ] && [ "$(bar; rest)" = "$(cat $T/bar $T/rest 2>/dev/null)" ]; }
draw() {
    n=$(cat $T/partials 2>/dev/null)
    if below_ok && [ "${n:-6}" -lt 6 ]; then
        n=$((n + 1)); full=; kind="partial $n"
    else
        n=0; full=-f; kind=full
    fi
    /usr/sbin/eips $full -g $T/shown.png > /dev/null || return 1
    echo $n > $T/partials
    echo "$(date) $kind" >> $T/draws
    sleep 2
    bar > $T/bar
    rest > $T/rest
}
[ -f $T/pid ] && kill -0 "$(cat $T/pid)" 2>/dev/null && exit 0
echo $$ > $T/pid
if [ "$1" != now ]; then
    case "$(date +%M)" in
        *1|*6) ;;
        *)  if below_ok && [ "$(bar)" != "$(cat $T/bar)" ]; then
                draw
                echo "$(date) top bar covered" >> $T/repairs
            fi
            rm -f $T/pid
            exit 0 ;;
    esac
fi
. $D/pi.conf
/usr/bin/lipc-set-prop com.lab126.powerd preventScreenSaver 1
export HOME=$D
for try in 1 2 3; do
    /usr/bin/dbclient -p "${PORT:-22}" -I 20 -i $D/key "$HOST" picture > $T/new.png 2> $T/err < /dev/null &
    job=$!
    for sec in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
        kill -0 $job 2>/dev/null || break
        sleep 1
    done
    kill $job 2>/dev/null
    wait $job 2>/dev/null
    if grep -q IEND $T/new.png; then
        rm -f $T/fails
        new=$(md5sum < $T/new.png)
        if [ "$new" != "$(cat $T/shown 2>/dev/null)" ] || ! untouched; then
            cp $T/new.png $T/shown.png
            draw && echo "$new" > $T/shown
            date > $T/last
        fi
        rm -f $T/pid
        exit 0
    fi
    sleep 10
done
# After about 15 minutes of failures, restart the Kindle's Wi-Fi once.
echo x >> $T/fails
if [ "$(grep -c x $T/fails)" -ge 3 ]; then
    rm -f $T/fails
    /usr/bin/lipc-set-prop com.lab126.cmd wirelessEnable 0
    sleep 5
    /usr/bin/lipc-set-prop com.lab126.cmd wirelessEnable 1
fi
rm -f $T/pid
