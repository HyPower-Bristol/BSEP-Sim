# inletfx.py: hot-wall T per mm, plain inlet (2016) against mapped inlet (4509)
import numpy as np, vtk
from paraview.simple import *
from paraview import servermanager as sm
from vtk.numpy_interface import dataset_adapter as dsa
def f(t):
    r=OpenFOAMReader(FileName=r'\\wsl.localhost\Ubuntu-24.04\home\ethan\r2s\cht\d280_silica30_c\case.foam'); r.CaseType='Reconstructed Case'; r.Createcelltopointfiltereddata=0; r.MeshRegions=['/solid/patch/hotWall']; r.CellArrays=['T']; r.UpdatePipelineInformation(); c=CellSize(Input=MergeBlocks(Input=r)); c.UpdatePipeline(t); raw=sm.Fetch(c); d=dsa.WrapDataObject(raw); q=vtk.vtkCellCenters(); q.SetInputData(raw); q.Update(); return np.array(dsa.WrapDataObject(q.GetOutput()).Points)[:,0]*1e3,np.array(d.CellData['T']),np.array(d.CellData['Area'])
x,a,A=f(2002.); x,b,A=f(4791.); print('peak %.2f -> %.2f'%(a.max(),b.max()))
for c in range(20,-22,-1): m=(x>c-.5)&(x<=c+.5); print('x %d: mean T_wg %.1f -> %.1f (%+.2f), max face change %.2f'%(c,(a[m]*A[m]).sum()/A[m].sum(),(b[m]*A[m]).sum()/A[m].sum(),((b-a)[m]*A[m]).sum()/A[m].sum(),abs(b-a)[m].max())) if c%2==0 or abs(c)<4 else None
