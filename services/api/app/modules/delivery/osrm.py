"""Bounded OSRM road matrix. No public routing provider by default."""
from dataclasses import dataclass
import json
import math
from urllib.parse import urlsplit
import httpx

class RouterUnavailable(RuntimeError):pass
class Unreachable(RuntimeError):pass

@dataclass
class Matrix:
    durations:list[list[float|None]]
    distances:list[list[float|None]]
    basis:str='OSRM road-network estimate (not live traffic)'
    def subset(self,indices):
        return Matrix([[self.durations[i][j] for j in indices] for i in indices],
                      [[self.distances[i][j] for j in indices] for i in indices],self.basis)

def checked_grid(value,n):
    if not isinstance(value,list) or len(value)!=n:raise RouterUnavailable('Invalid matrix dimensions')
    for row in value:
        if not isinstance(row,list) or len(row)!=n:raise RouterUnavailable('Invalid matrix dimensions')
        for v in row:
            if v is not None and (isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not 0<=v<=10000000):
                raise RouterUnavailable('Invalid matrix value')
    return value

def road_matrix(base,nodes,client=None):
    if not base:raise RouterUnavailable('Local OSRM not configured')
    url=urlsplit(base)
    # Real addresses are not sent to a shared demo service. Loopback only.
    if url.scheme!='http' or url.hostname not in ('localhost','127.0.0.1','::1') or url.username or url.password or url.query or url.fragment or url.path not in ('','/'):
        raise RouterUnavailable('OSRM must be a local loopback HTTP service')
    if not 2<=len(nodes)<=20:raise ValueError('Matrix supports two to twenty points')
    if any(not(-90<=n.lat<=90 and -180<=n.lon<=180) for n in nodes):raise ValueError('Invalid routing coordinate')
    coords=';'.join(f'{n.lon:.6f},{n.lat:.6f}' for n in nodes)
    endpoint=base.rstrip('/')+'/table/v1/driving/'+coords
    own=client is None
    client=client or httpx.Client(timeout=httpx.Timeout(3.,connect=1.),follow_redirects=False,trust_env=False)
    try:
        with client.stream('GET',endpoint,params={'annotations':'duration,distance','radiuses':';'.join(['500']*len(nodes))}) as response:
            if response.status_code not in (200,400):raise RouterUnavailable('OSRM service unavailable')
            data=bytearray()
            for chunk in response.iter_bytes():
                if len(data)+len(chunk)>262144:raise RouterUnavailable('OSRM response exceeds limit')
                data.extend(chunk)
        try:result=json.loads(data)
        except ValueError as e:raise RouterUnavailable('Invalid OSRM response') from e
        if not isinstance(result,dict):raise RouterUnavailable('Invalid OSRM response')
        if result.get('code') in ('NoTable','NoSegment','NoRoute'):raise Unreachable('No routable path for supplied points')
        if result.get('code')!='Ok':raise RouterUnavailable('OSRM rejected matrix request')
        n=len(nodes)
        durations=checked_grid(result.get('durations'),n);distances=checked_grid(result.get('distances'),n)
        # Never invent a link where the road engine reports null.
        for i in range(n):
            for j in range(n):
                if (durations[i][j] is None)!=(distances[i][j] is None):
                    raise RouterUnavailable('Inconsistent OSRM matrix')
        return Matrix(durations,distances)
    except httpx.HTTPError as e:raise RouterUnavailable('OSRM connection failed') from e
    finally:
        if own:client.close()
