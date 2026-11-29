# Related work

Li et al., IEEE Transactions on Information Forensics and Security 19 (2024), 8275–8290, describe PowerGuard. Its authors reconstructed CNC trajectories from servomotor currents and checked for deviation from the trajectory specified by G-code. It is a direct comparator for motion inference from electrical signals. This comparison uses the published abstract. [DOI](https://doi.org/10.1109/TIFS.2024.3451362)

Pu et al., Engineering 32 (2024), 186–201, section 7.2, used a separate robot-power measurement to cross-check reported robot movements. EP2226929A1, published in 2010, describes a drive architecture comparing movement measurements with an estimate obtained from electrical current. Both should be considered before attributing a result to the addition of an independent current measurement. [Pu et al.](https://doi.org/10.1016/j.eng.2023.01.013) · [EP2226929A1](https://patents.google.com/patent/EP2226929A1/en)

US9185100B1 describes committing to fresh motion readings in a device-pairing protocol. Bjorndal et al. used natural DC-link variation in a photovoltaic inverter to check terminal measurements without adding a probing signal. Each supplies a relevant comparison for an element of P2. [US9185100B1](https://patents.google.com/patent/US9185100B1/en) · [Bjorndal et al.](https://doi.org/10.3390/en19122851)

The experiment proposed here asks whether ordinary repeated commands contain extra information about this specific execution, after accounting for the known command, load and history. Its comparison also fixes the exact downstream trace before the private measurement can become available to the reporting interface. The measured benefit of that combination on a physical drive remains open.
