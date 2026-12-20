import openmc

# ------------------------------------------------------------------ materials
fuel = openmc.Material(name="UO2 4.5%")
fuel.add_element("U", 1.0, enrichment=4.5)
fuel.add_element("O", 2.0)
fuel.set_density("g/cm3", 10.4)

zirc = openmc.Material(name="Zircaloy")
zirc.add_element("Zr", 1.0)
zirc.set_density("g/cm3", 6.55)

water = openmc.Material(name="Water")
water.add_element("H", 2.0)
water.add_element("O", 1.0)
water.set_density("g/cm3", 0.72)
water.add_s_alpha_beta("c_H_in_H2O")

materials = openmc.Materials([fuel, zirc, water])

# ------------------------------------------------------------------ geometry
fuel_or = openmc.ZCylinder(r=0.4096)
clad_ir = openmc.ZCylinder(r=0.4180)
clad_or = openmc.ZCylinder(r=0.4750)
box = openmc.model.RectangularPrism(1.26, 1.26, boundary_type="reflective")

fuel_cell = openmc.Cell(fill=fuel, region=-fuel_or)
gap_cell = openmc.Cell(fill=None, region=+fuel_or & -clad_ir)
clad_cell = openmc.Cell(fill=zirc, region=+clad_ir & -clad_or)
water_cell = openmc.Cell(fill=water, region=+clad_or & -box)

geometry = openmc.Geometry([fuel_cell, gap_cell, clad_cell, water_cell])

# ------------------------------------------------------------------ settings
settings = openmc.Settings()
settings.batches = 150
settings.inactive = 50
settings.particles = 10000
settings.source = openmc.IndependentSource(space=openmc.stats.Point())

# ------------------------------------------------------------------ tallies
tally = openmc.Tally(name="fuel rates")
tally.filters = [openmc.CellFilter([fuel_cell]), openmc.EnergyFilter([0.0, 0.625, 20.0e6])]
tally.scores = ["flux", "fission", "absorption"]
tallies = openmc.Tallies([tally])

model = openmc.model.Model(geometry, materials, settings, tallies)
sp_path = model.run()
