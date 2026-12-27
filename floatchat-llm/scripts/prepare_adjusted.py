"""Store local plausibility indicators separately from official Argo QC flags."""
from adjusted_inventory import ROOT
import pyarrow.parquet as pq
import pyarrow as pa
import numpy as np

def annotate(table):
    def val(col):
        return table[col].to_numpy()
    p=val('pressure')
    ids=val('profile_index')
    for var,limits in [('temperature',(6.,2.)),('salinity',(.9,.3))]:
        x=val(var)
        possible=(val(var+'_qc')==1)&(val('pressure_qc')==1)&np.isfinite(x)
        valid=possible.copy()
        for offset in [1,-1]:
            gap=(p-np.roll(p,offset))*offset
            valid &= np.roll(possible,offset)&(ids==np.roll(ids,offset))&(gap>0)&(gap<=25)
        valid[[0,-1]]=False
        a,b=np.roll(x,1),np.roll(x,-1)
        score=np.abs(x-(a+b)/2)-np.abs(a-b)/2
        flag=np.where(valid,score>np.where(p<500,*limits),-1).astype('int8')
        table=table.append_column(var+'_spike',pa.array(flag))
    return table

def prepare(name):
    src=pq.ParquetFile(ROOT/f'{name}.parquet')
    dest=ROOT/f'{name}_checked.parquet'
    tmp=dest.with_suffix('.building')
    out=None
    try:
        for k in range(src.num_row_groups):
            t=src.read_row_group(k)
            if len(set(t['platform'].to_numpy()))!=1:raise ValueError('Expected one float per group')
            t=annotate(t)
            if out is None:out=pq.ParquetWriter(tmp,t.schema,compression='zstd')
            out.write_table(t)
    finally:
        if out:out.close()
    tmp.replace(dest)
    print(name,src.metadata.num_rows,flush=True)
if __name__=='__main__':
    for name in ['Sprof','prof']:prepare(name)
