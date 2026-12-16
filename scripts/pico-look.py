"""Apply the PICO palette, split sleeper shading and adjust gift UVs after export."""
import json
import struct
from pathlib import Path
from pico_lighting import probe, robot_normals, snow_field

assets = Path(__file__).resolve().parents[1] / 'app/src/main/assets'

# Linear emissive floor, roughness and metallic multipliers for the existing PBR maps.
profiles = {
    'leviathan': ([.63,.74,.91], .83, .78),
    'house': ([.95,.78,.54], .92, .21),
    'tree': ([.68,.82,.74], .94, .18),
    'deer': ([.86,.71,.55], .89, .28),
    'sled': ([.88,.72,.47], .73, .57),
    'clockwork': ([.24,.21,.17], .28, .86),
    'train': ([.86,.70,.52], .81, .62),
    'parcel': ([.61,.47,.42], .53, .16),
    'bow': ([.9,.72,.45], .33, .45),
    'rail': ([.18,.14,.08], .22, .94),
    'star': ([.39,.24,.045], .19, .96),
}
effects = {
    'village': {'body': ([.94,.73,.51],1), 'bloom': ([1,.58,.21],.76)},
    'orrery': {'aurora': ([.48,.79,1],.528), 'body': ([.78,.63,.44],1),
               'bloom': ([.92,.78,.55],.68)},
    'river': {'body': ([.52,.8,1],.85), 'bloom': ([.64,.82,1],.75)},
}

def satin_gradient(scene, tail):
    # The parcel's lookup texture stores gold, enamel, navy and ivory in four rows.
    # V selects the band. Vary U over flat fronts so they catch the key at top left.
    attrs = scene['meshes'][0]['primitives'][0]['attributes']
    pos, normal, uv = [scene['accessors'][attrs[k]] for k in ('POSITION','NORMAL','TEXCOORD_0')]
    view = scene['bufferViews'][pos['bufferView']]
    assert pos['bufferView'] == normal['bufferView'] == uv['bufferView']
    assert all(a['componentType'] == 5126 for a in (pos,normal,uv))
    data = bytearray(tail)
    for i in range(pos['count']):
        start = 8 + view.get('byteOffset',0) + i * view['byteStride']
        x,y,_ = struct.unpack_from('<3f',data,start+pos.get('byteOffset',0))
        _,_,nz = struct.unpack_from('<3f',data,start+normal['byteOffset'])
        index = start + uv['byteOffset']
        _,v = struct.unpack_from('<2f',data,index)
        if nz > .995 and v < .5:
            u = (.81 if v >= .25 else .765) + .22*y - .095*x
            struct.pack_into('<f',data,index,u)
    return data

def walnut_sleepers(scene, tail):
    # gift.cjs assigns the third atlas band exclusively to the 68 sleepers.
    # Split indices once, retaining the original vertex stream and gold rails.
    primitives = scene['meshes'][0]['primitives']
    if len(primitives) == 1:
        rail = primitives[0]
        uv = scene['accessors'][rail['attributes']['TEXCOORD_0']]
        view = scene['bufferViews'][uv['bufferView']]
        assert 'indices' not in rail and uv['componentType'] == 5126
        offset = 8 + view.get('byteOffset',0) + uv['byteOffset'] + 4
        groups = [[],[]]
        for i in range(uv['count']):
            v = struct.unpack_from('<f',tail,offset+i*view['byteStride'])[0]
            groups[int(.5 <= v < .75)].append(i)
        assert len(groups[1]) == 68*36 and uv['count'] < 65536
        data = bytearray(tail[8:])
        primitives.append(dict(rail,material=1))
        scene['materials'].append({'name':'Walnut','doubleSided':True})
        for primitive,ids in zip(primitives,groups):
            indices = struct.pack(f'<{len(ids)}H',*ids)
            primitive['indices'] = len(scene['accessors'])
            scene['accessors'].append(dict(bufferView=len(scene['bufferViews']),
                componentType=5123,count=len(ids),type='SCALAR'))
            scene['bufferViews'].append(dict(buffer=0,byteOffset=len(data),
                byteLength=len(indices),target=34963))
            data.extend(indices)
        scene['buffers'][0]['byteLength'] = len(data)
        tail = struct.pack('<I4s',len(data),b'BIN\0') + data
    wood = scene['materials'][1]
    assert wood['name'] == 'Walnut'
    wood['pbrMetallicRoughness'] = dict(baseColorFactor=[.042,.012,.004,1],
                                       roughnessFactor=.94,metallicFactor=0)
    wood['emissiveFactor'] = [.018,.005,.001]
    return tail

def apply(name):
    path = assets / (name + '.glb')
    data = path.read_bytes()
    magic, version, total, length, kind = struct.unpack_from('<4sIII4s', data)
    assert (magic,version,total,kind) == (b'glTF',2,len(data),b'JSON')
    scene = json.loads(data[20:20+length])
    for index,mat in enumerate(scene['materials']):
        if mat.get('name') in ('Walnut','Snow'):
            continue
        pbr = mat['pbrMetallicRoughness']
        if name in ('nimbus','nova','teachL','teachR'):
            pbr['baseColorFactor']=[.06,.06,.06,1]
            continue
        if name in profiles:
            emission, rough, metal = profiles[name]
            pbr.update(roughnessFactor=rough, metallicFactor=metal)
            if name=='clockwork':
                pbr.pop('metallicRoughnessTexture',None)
            if name=='star' and index==1:
                emission=[.29,.095,.008]
            if name not in ('star','clockwork','rail'):
                emission=[round(v*.71,4) for v in emission]
        else:
            emission, alpha = effects[name][mat['name']]
            pbr['baseColorFactor'] = [.09,.09,.09,alpha]
            if name == 'village' and mat['name'] == 'body':
                pbr['baseColorFactor'] = [1,.86,.67,1]
        mat['emissiveFactor'] = emission
    tail = data[20+length:]
    if name == 'village':
        tail = snow_field(scene,tail)
        scene['materials'][-1]['emissiveFactor']=[.87,.82,.79]
    if name == 'clockwork':
        tail = robot_normals(scene,tail)
    if name == 'parcel':
        tail = satin_gradient(scene,tail)
    if name == 'rail':
        tail = walnut_sleepers(scene,tail)
    header = json.dumps(scene,separators=(',',':')).encode()
    header += b' ' * (-len(header) % 4)
    packed = struct.pack('<4sIII4s',magic,version,20+len(header)+len(tail),len(header),kind) + header + tail
    if packed != data:
        path.write_bytes(packed)

if __name__ == '__main__':
    probe(assets/'winter.ktx')
    for model in (*profiles,*effects,'nimbus','nova','teachL','teachR'):
        apply(model)
