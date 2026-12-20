"""Publish only examples backed by a full local integration run."""
import json, re, textwrap
from pathlib import Path

base=Path(__file__).resolve().parent
groups={
    'psy':['Python','psycopg_pool','psycopg 3.3.10 · psycopg_pool 3.3.4','Use libpq file paths for your client key pair or a rotating password file.'],
    'hikari':['Java','HikariCP','HikariCP 7.0.2 · pgJDBC 42.7.15','Configure pgJDBC through the JDBC URL and compare two ways to supply a password.'],
    'node':['Node.js','pg.Pool','pg 8.23.1','Use a connection string for certificates or a callback for passwords and tokens.'],
    'async':['Python','asyncpg','asyncpg 0.32.0','Compare certificate paths with a shared SSLContext and read secrets on demand.'],
    'dbcp':['Java','Commons DBCP 2','Commons DBCP 2.14.0 · pgJDBC 42.7.15','Rotate credentials through pgJDBC settings in a BasicDataSource.'],
    'pg8000':['Python','pg8000','pg8000 1.31.8 · SQLAlchemy 2.1.10','Build a fresh SSLContext inside a SQLAlchemy QueuePool connection factory.'],
}
files={'python':'python_pool.py','node':'node/rotation.js','java':'java/Rotation.java',
       'rust':'rust/src/main.rs','go':'go/main.go','oldgo':'go/main.go','dotnet':'dotnet/Program.cs'}
cases=json.loads((base/'cases.json').read_text())
report=json.loads((base/'results.json').read_text())
assert len(cases)==len(report['results'])
for case in cases:
    assert report['results'][case['id']]==case.pop('expect')
    assert case['group'] in groups
    case['file']=files[case.pop('runner')]
    source=(base/case['file']).read_text()
    pattern=r'(?:#|//) snippet '+case.pop('snippet')+r'\n(.*?)\n *(?:#|//) end'
    code=textwrap.dedent(re.search(pattern,source,re.S)[1])
    case['code']=code
    if case['access']!='code' and case['id'].endswith(('cert','pass','path','psy-password')):
        url=''.join(re.findall(r'["\x60]([^"\x60]+)["\x60]',code.split('pool = await')[0]))
        if 'postgres' in url and 'sslmode' in url:
            case['url']=url.replace('${port}','5432').replace('{port}','5432').replace('127.0.0.1:/','127.0.0.1:5432/')
out=base.parent/'docs/data.js'
out.write_text('const data = '+json.dumps(dict(**report,cases=cases,groups=groups),indent=2,ensure_ascii=False)+';\n')
