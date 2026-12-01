#!/usr/bin/env python3
"""AETHER-418: run frozen unittest suites with source blob-pin checks.
A mismatch is recorded, never repaired. Results are observations, not authority.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

PINS = {
    405: ('ee3e612668e5b832f3eeee5ed308bf4e00a8a61d', 'c5b1ef29496eae5157155a7c12d5ce70fa17c011'),
    406: ('4c3662288ff46fff922d1969bdb18f149d10bd1f', 'f318d2045174e7330fbf3e79a5fcd0e2361d3311'),
    407: ('7c4bffdee5ef3a63a32f6181ab9d07701d1c56a7', '28ac2986c3d1ed7fbf3410d981b2cc80d2b9e748'),
    408: ('21f92f249572cadf749b866dcd68a22baa728784', '7f5dac22713745e11717abc431af1af04afda738'),
    409: ('c2a9ac70f5d2a7382d6fff695a7ca66ba2844ab6', '0e6a67dff395d04ce8ce61c12aa9c5c378f7bae8'),
    410: ('5d4ee1e5162cb576a1d7a547603cc8a1e81be5e8', '0c0525a653b26156a3fa57d1235e692dafac9431'),
    411: ('2266583cf1fb7b7be7ff5c7308ccda272f250c79', 'bf950f0335b2caefc9f8229b5369aa0d8ce76592'),
    412: ('a205299d39e38567a97b5e0bff44f47a826d1dc8', '8a4bf1e878a5c558380508a867cf3fa262023786'),
    413: ('ad181e70a3d7fb25874b968376a901d0ae871ecb', '582d0bdb6aa674965adea15000fa48b5d735ad7f'),
    414: ('b7b3cc043a21719b7e6f0e1c60ac33ec05b561d6', '2fbfd2943716ac4d070419e2f0b002d0dbc18fb1'),
    415: ('7ba2b9b849f6c6fbdcd5873f67555bc6da72c594', 'ad5b0ecc8b0d4115ab77fd9f9d3550584e618d8e'),
    416: ('ed4367c11a592fc5f70913a9de00936c1dfea9f4', 'e9d19bb452e48926a238fc230056f88ce9285b28'),
    417: ('43c8d23b386aaa574798c7c4b8a7c132754cc40d', '17bbc70dd47faf0a3bbcc8a24a12600e3dde7993'),
}
HOLD = {'operational_authority':'HOLD','physical_act_allowed':False,
        'independent_custody_verified':False,'trusted_timestamp_verified':False,
        'historical_finality_verified':False,'physical_qualification_percent':0}

def git_blob(data):
    return hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()

def check_phase(root, number, timeout=90, max_output=1048576):
    directory=Path(root)/'aether'/str(number)
    filenames=sorted(directory.glob('*.py')) if directory.is_dir() else []
    if len(filenames)!=2:
        return {'phase':number,'classification':'SOURCE_FILES_NOT_EXACTLY_TWO_HOLD',
                'observed_python_files':[p.name for p in filenames]}
    actual=tuple(git_blob(p.read_bytes()) for p in filenames)
    # Compare *sets*: some phases have differently named source/test modules.
    if set(actual)!=set(PINS[number]):
        return {'phase':number,'classification':'FROZEN_SOURCE_MISMATCH_HOLD',
                'observed_git_blobs':dict(zip((p.name for p in filenames),actual))}
    with tempfile.TemporaryFile() as output:
        try:
            proc=subprocess.run([sys.executable,'-m','unittest','discover',
                 '-s',str(directory),'-p','test_*.py','-v'],cwd=root,
                 stdout=output,stderr=subprocess.STDOUT,timeout=timeout,check=False)
        except subprocess.TimeoutExpired:
            return {'phase':number,'classification':'REGRESSION_TIMEOUT_HOLD'}
        total=output.tell()
        output.seek(0)
        digest=hashlib.sha256()
        while block:=output.read(65536):digest.update(block)
    return {'phase':number,'classification':('FROZEN_REGRESSION_PASS_HOLD' if
            proc.returncode==0 and 0<total<=max_output else 'FROZEN_REGRESSION_FAILURE_HOLD'),
            'exit_code':proc.returncode,'combined_output_bytes':total,
            'combined_output_sha256':digest.hexdigest(),
            'output_over_limit':total>max_output}

def run_all(root):
    records=[check_phase(root,n) for n in sorted(PINS)]
    return {**HOLD,'schema':'AETHER-418/actual-regression-v1',
            'records':records,'qualified_count':sum(r['classification']=='FROZEN_REGRESSION_PASS_HOLD' for r in records),
            'phase_count':len(records),'all_passed':all(r['classification']=='FROZEN_REGRESSION_PASS_HOLD' for r in records)}

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('.'))
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=run_all(a.root.resolve());a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('xb') as f:f.write(json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n')
    print(json.dumps({'qualified_count':result['qualified_count'],'total':result['phase_count'],'all_passed':result['all_passed']}))
    return 0 if result['all_passed'] else 1
if __name__=='__main__':raise SystemExit(main())
