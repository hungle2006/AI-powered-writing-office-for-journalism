"""Pure helpers shared by tests and Blender; no stepped RNA slices."""
import math

def sample_indices(count,limit=256):
    if count<0 or limit<1: raise ValueError("Invalid sample size")
    if count<=limit: return range(count)
    if limit==1: return (0,)
    return tuple(i*(count-1)//(limit-1) for i in range(limit))

def sample_collection(collection,transform,limit=256):
    return [tuple(transform(collection[i])) for i in sample_indices(len(collection),limit)]

def displacement(before,after):
    if len(before)!=len(after) or not before: raise ValueError("Vertex sample mismatch")
    if any(not math.isfinite(v) for p in before+after for v in p): raise ValueError("Nonfinite deformation")
    return max(math.dist(a,b) for a,b in zip(before,after))
