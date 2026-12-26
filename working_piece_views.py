"""Small orthographic CAD illustrations for printed pieces without tool references."""
import numpy as np


def view(**kwargs):
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData,vtkCellArray
    from vtkmodules.vtkFiltersCore import vtkPolyDataNormals
    from vtkmodules.vtkRenderingCore import vtkRenderer,vtkWindowToImageFilter,vtkActor,vtkPolyDataMapper,vtkRenderWindow
    import vtkmodules.vtkRenderingOpenGL2
    from vtkmodules.vtkIOImage import vtkPNGWriter
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    kwargs.setdefault("size",800)
    kwargs.setdefault("eye",(0.60,0.70,1.15))
    renderer=vtkRenderer()
    renderer.SetBackground(1,1,1)
    renderer.SetBackgroundAlpha(0)
    for mesh,colour in kwargs["objects"]:
        points=vtkPoints()
        points.SetData(numpy_to_vtk(np.asarray(mesh.vertices),deep=True))
        cells=vtkCellArray()
        offsets=np.arange(0,mesh.faces.size+1,3,dtype=np.int64)
        cells.SetData(numpy_to_vtkIdTypeArray(offsets,deep=True),
                      numpy_to_vtkIdTypeArray(np.array(mesh.faces,dtype=np.int64).ravel(),deep=True))
        poly=vtkPolyData()
        poly.SetPoints(points)
        poly.SetPolys(cells)
        normals=vtkPolyDataNormals()
        normals.SetInputData(poly)
        normals.SetFeatureAngle(38)
        mapper=vtkPolyDataMapper()
        mapper.SetInputConnection(normals.GetOutputPort())
        actor=vtkActor()
        actor.SetMapper(mapper)
        actor.GetProperty().SetColor(*colour)
        actor.GetProperty().SetInterpolationToPhong()
        actor.GetProperty().SetAmbient(.27)
        actor.GetProperty().SetDiffuse(.80)
        actor.GetProperty().SetSpecular(.12)
        actor.GetProperty().SetSpecularPower(30)
        renderer.AddActor(actor)
    window=vtkRenderWindow()
    window.SetOffScreenRendering(1)
    window.SetAlphaBitPlanes(1)
    window.SetSize(kwargs["size"],kwargs["size"])
    window.AddRenderer(renderer)
    camera=renderer.GetActiveCamera()
    camera.SetPosition(*kwargs["eye"])
    camera.SetViewUp(0,1,0)
    camera.ParallelProjectionOn()
    renderer.ResetCamera()
    try:
        window.Render()
        capture=vtkWindowToImageFilter()
        capture.SetInput(window)
        capture.SetInputBufferTypeToRGBA()
        capture.ReadFrontBufferOff()
        capture.Update()
        writer=vtkPNGWriter()
        writer.SetFileName(str(kwargs["path"]))
        writer.SetInputConnection(capture.GetOutputPort())
        writer.Write()
    finally:
        window.Finalize()


DARK=(0,.49,.52)
LIGHT=(.16,.76,.78)
