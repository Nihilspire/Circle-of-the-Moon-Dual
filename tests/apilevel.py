"""apilevel.py [api-versions.xml] - every Android and Java class, method and field the app's compiled code names, against the version of Android that brought it:
nothing newer than the manifest's minSdkVersion may be called, but what's in GUARDED (each asks SDK_INT first). `javac --release 8` lets such calls through
(0.15's Export save used java.nio.file, Android 8's, in an app for Android 6). Needs android.jar and an SDK's api-versions.xml; the app is compiled anew."""
import glob, os, re, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); H = os.path.expanduser('~'); JAR = os.environ.get('ANDROID_JAR', H + '/src/platforms/android-33/android.jar')
# (the app's class, what it calls): the code asks for this version of Android first
GUARDED = {('MainActivity', 'android/view/View.setDefaultFocusHighlightEnabled'), ('MainActivity', 'android/widget/EditText.setAutofillHints')}
GUARDED_CLASS = {'Crash': ('android/app/ApplicationExitInfo', 'android/app/ActivityManager.getHistoricalProcessExitReasons')}
def main():
    xs = sys.argv[1:] or sorted(glob.glob(H + '/android/sdk/platforms/*/data/api-versions.xml')); assert xs, 'no api-versions.xml'
    api = {}
    for c in ET.parse(xs[-1]).getroot().iter('class'):
        s = int(float(c.get('since', '1'))); m = {}
        for x in c:
            if x.tag in ('method', 'field'): m[x.get('name')] = int(float(x.get('since', s)))
        api[c.get('name')] = (s, m, [x.get('name') for x in c if x.tag in ('extends', 'implements')])
    low = int(re.search(r'minSdkVersion="(\d+)"', open(R + '/app/AndroidManifest.xml', encoding='utf-8').read()).group(1))
    def since(cls, name, seen=()):
        """the lowest version in which cls has it, itself or from a parent; None: not in the list"""
        if cls not in api or cls in seen: return None
        s, m, up = api[cls]; got = [m[name]] if name in m else []
        got += [v for u in up for v in [since(u, name, seen + (cls,))] if v is not None]
        return max(s, min(got)) if got else None
    o = tempfile.mkdtemp(); src = glob.glob(R + '/app/src/**/*.java', recursive=True); gen = o + '/gen'; os.makedirs(gen)
    subprocess.run(['aapt', 'package', '-f', '-m', '-J', gen, '-M', R + '/app/AndroidManifest.xml', '-S', R + '/app/res', '-I', JAR], check=True)
    subprocess.run(['javac', '-nowarn', '--release', '8', '-encoding', 'UTF-8', '-cp', JAR, '-d', o + '/c'] + src + glob.glob(gen + '/**/*.java', recursive=True), check=True, stderr=subprocess.DEVNULL)
    cs = glob.glob(o + '/c/**/*.class', recursive=True); bad = {}; seen = n = 0; asked = set()
    said = subprocess.run(['javap', '-v', '-p'] + cs, capture_output=True, text=True, check=True).stdout      # one javap for them all: one each took minutes on a busy PC
    said = re.split(r'^Classfile (.+)$', said, flags=re.M)[1:]; said = dict(zip(said[::2], said[1::2])); assert set(said) == set(cs), 'javap left classes out'
    for f in cs:
        me = os.path.basename(f)[:-6]; outer = me.split('$')[0]; t = said[f]
        refs = [(m[1].strip('"'), m[2].strip('"') + (':' + m[3] if m[0] != 'Fieldref' else '')) for m in re.findall(r'= (Methodref|InterfaceMethodref|Fieldref)\s+\S+\s+// (\S+?)\.("?[\w<>$]+"?):(\S+)', t)]
        refs += [(m.strip('"'), None) for m in re.findall(r'= Class\s+\S+\s+// (\S+)', t)]
        for cls, name in refs:
            cls = cls.lstrip('[').removeprefix('L').rstrip(';') if cls.startswith('[') else cls
            if cls not in api: continue
            name = name and name.replace(':', ''); v = since(cls, name) if name else api[cls][0]; n += 1
            if v is None: continue
            seen += 1
            if v <= low: continue
            what = cls + ('.' + name.split('(')[0] if name else '')
            if (outer, what) in GUARDED or any(what.startswith(g) for g in GUARDED_CLASS.get(outer, ())): asked.add(what); continue
            bad.setdefault((outer, what), v)
    assert len(cs) > 20 and seen > 800, 'too little looked at: %d classes, %d references' % (len(cs), seen)
    for (c, w), v in sorted(bad.items()): print('FAIL %s uses %s: Android API %d, the app is for %d' % (c, w, v, low))
    print('apilevel: %d classes, %d of %d references known, behind a version check: %s' % (len(cs), seen, n, ', '.join(sorted(asked)))); print('FAILED' if bad else 'PASS'); return bool(bad)
if __name__ == '__main__': sys.exit(main())
