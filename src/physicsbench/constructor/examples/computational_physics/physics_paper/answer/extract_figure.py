"""Extract plotted line centres from the publisher's high-resolution vector PDF."""
import argparse
import hashlib
from pathlib import Path

import numpy as np
import pdfplumber

PDF_HASH = "41a99768076c33b66e1dfbd7715c117e1844638a2807318eb68fb2757094fec7"
BLUE = (0.17647, 0.3451, 0.45098)


def line_samples(curve, xlim, ylim, times):
    points = []
    u = np.linspace(0, 1, 201)[1:, None]
    for command, *coords in curve["path"]:
        if command in ("m", "l"):
            points.append(np.array(coords, dtype=float))
        elif command == "c":
            a = points[-1][-1]
            b, c, d = map(np.array, coords)
            points.append((1-u)**3*a + 3*(1-u)**2*u*b + 3*(1-u)*u**2*c + u**3*d)
        else:
            raise ValueError(f"Unexpected PDF path command {command}")
    x, top = np.vstack(points).T
    x0, x1, xmax = xlim
    top0, bottom, high, low = ylim
    time = (x-x0)*xmax/(x1-x0)
    if np.any(np.diff(time) < 0) or abs(time[0]) > 1e-4 or abs(time[-1]-xmax) > 1e-4:
        raise ValueError("Path does not span the expected axis")
    return np.interp(times, time, high+(top-top0)*(low-high)/(bottom-top0))


def read_curve(page, left, right, dashed, ylim, xmax, times, color=BLUE):
    paths = [c for c in page.curves if abs(c["x0"]-left)<0.01
             and abs(c["x1"]-right)<0.01 and c["top"]<220
             and np.allclose(c["stroking_color"], color) and bool(c["dash"][0])==dashed]
    if len(paths) != 1:
        raise ValueError(f"Expected one curve, found {len(paths)}")
    return line_samples(paths[0], (left, right, xmax), ylim, times)


def extract(pdf, out):
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != PDF_HASH:
        raise ValueError("Use the publisher's high-resolution PDF identified in the source note")
    out.mkdir(parents=True, exist_ok=True)
    with pdfplumber.open(pdf) as doc:
        times = np.arange(201)
        axis = (78.952, 206.896, 200, 0)
        curves = [read_curve(doc.pages[12], l, r, dash, axis, 200, times)
                  for l,r,dash in [(108.901,232.594,True),(108.901,232.594,False),
                                   (274.316,398.498,False)]]
        np.savetxt(out/"figure4_digitized.csv", np.column_stack([times,*curves]),
                   delimiter=",", fmt="%.8f", header="t,optimal,mean_lambda1,mean_lambda0p2", comments="")
        colors = {"a1_b2": (0.74902,0.58824,0.38824),
                  "a0p5_b2": (0.74902,0.72941,0.62353),
                  "a0_b1": (0.003922,0.086274,0.25098),
                  "a0_b3": (0.48235,0.65098,0.58824)}
        others = [times]
        headers = ["t"]
        for label, color in colors.items():
            for l,r,dash,name in [(108.901,232.594,True,"optimal"),
                                  (108.901,232.594,False,"mean_lambda1"),
                                  (274.316,398.498,False,"mean_lambda0p2")]:
                others.append(read_curve(doc.pages[12],l,r,dash,axis,200,times,color))
                headers.append(label+"_"+name)
        np.savetxt(out/"figure4_other_waves.csv",np.column_stack(others),delimiter=",",
                   fmt="%.8f",header=",".join(headers),comments="")
        right_opt = [times]
        right_names = ["t"]
        for label,color in {"a0_b2":BLUE,**colors}.items():
            right_opt.append(read_curve(doc.pages[12],274.316,398.498,True,axis,200,times,color))
            right_names.append(label)
        np.savetxt(out/"figure4_panel_b_optimal.csv",np.column_stack(right_opt),delimiter=",",
                   fmt="%.8f",header=",".join(right_names),comments="")
        times = np.linspace(0,1,501)
        axis = (79.038,205.377,1,0.6)
        curves = [read_curve(doc.pages[13], l, r, False, axis, 1, times)
                  for l,r in [(121.642,245.722),(288.582,412.664)]]
        np.savetxt(out/"figure5_digitized.csv",np.column_stack([times,*curves]),delimiter=",",
                   fmt="%.8f",header="t,mean_lambda1,mean_lambda0p2",comments="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.pdf, args.output)
