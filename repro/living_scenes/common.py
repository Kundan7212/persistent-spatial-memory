"""Run the authors' Living Scenes encoder and matcher files, unmodified, on CPU.

Replaced or skipped here (all outside the encoder and matcher):
  - pytorch3d.ops: farthest point sampling and nearest neighbours, plain PyTorch
  - the mesh extractor and registration helper: not needed for matching, empty stand-ins
  - package start-up code that imports the training stack: skipped
  - torch.load: weights are mapped to CPU
"""

import functools
import sys
import types
from pathlib import Path

import torch
import yaml


def sample_farthest_points(points, K=50, random_start_point=False, **_):
    batch, n, _ = points.shape
    k = min(K, n)
    rows = torch.arange(batch)
    idx = torch.zeros(batch, k, dtype=torch.long)
    if random_start_point:
        idx[:, 0] = torch.randint(n, (batch,))
    dist = torch.full((batch, n), float("inf"), dtype=points.dtype)
    for i in range(1, k):
        last = points[rows, idx[:, i - 1]].unsqueeze(1)
        dist = torch.minimum(dist, ((points - last) ** 2).sum(-1))
        idx[:, i] = dist.argmax(-1)
    return torch.gather(points, 1, idx.unsqueeze(-1).expand(-1, -1, points.shape[-1])), idx


def knn_points(p1, p2, K=1, return_nn=False, **_):
    d2, idx = (torch.cdist(p1, p2) ** 2).topk(K, dim=-1, largest=False)
    nn = None
    if return_nn:
        nn = torch.stack([p2[b][idx[b]] for b in range(p2.shape[0])])
    return d2, idx, nn


def install_stand_ins(repo):
    ops = types.ModuleType("pytorch3d.ops")
    ops.sample_farthest_points = sample_farthest_points
    ops.knn_points = knn_points
    knn = types.ModuleType("pytorch3d.ops.knn")
    knn.knn_points = knn_points
    root = types.ModuleType("pytorch3d")
    root.ops = ops
    sys.modules.update({"pytorch3d": root, "pytorch3d.ops": ops, "pytorch3d.ops.knn": knn})
    # These packages import the whole training stack when loaded. Register them as
    # plain folders so that only the encoder files we ask for are executed.
    package = "lib_shape_prior.core"
    for part in ["", ".models", ".models.utils", ".models.utils.occnet_utils"]:
        light = types.ModuleType(package + part)
        light.__path__ = [str(repo / (package + part).replace(".", "/"))]
        sys.modules[package + part] = light
    name = package + ".models.utils.occnet_utils.mesh_extractor2"
    mesh = types.ModuleType(name)
    mesh.Generator3D = object
    sys.modules[name] = mesh
    # The matcher module imports this helper for a different matching mode.
    pose = types.ModuleType("lib_more.pose_estimation")
    pose.kabsch_transformation_estimation = None
    sys.modules["lib_more.pose_estimation"] = pose


def load(repo, weights):
    """The authors' encoder with released weights, and their matcher."""
    repo, weights = Path(repo).resolve(), Path(weights).resolve()
    install_stand_ins(repo)
    sys.path[:0] = [str(repo), str(repo / "lib_shape_prior/core/lib/vec_sim3")]
    checkpoint = torch.load(weights, map_location="cpu", weights_only=True)
    print("weights load in safe mode, epoch", checkpoint["epoch"])
    # The authors' loader assumes a CUDA device.
    torch.load = functools.partial(torch.load, map_location="cpu", weights_only=True)

    from lib_more.matcher_new import sequential_matcher
    from model_utils import Shape_Prior

    config = repo / "weights/files_backup/model_config.yaml"
    encoder_type = yaml.safe_load(config.read_text())["model"]["encoder_type"]
    model = Shape_Prior(
        {"working_dir": str(repo), "field_cfg": str(config), "field_pt": str(weights)},
        model_id="check",
        use_double=False,
    ).eval()
    print("encoder", encoder_type, "parameters", sum(p.numel() for p in model.encoder.parameters()))
    return model, sequential_matcher
