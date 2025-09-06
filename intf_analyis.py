#!/usr/bin/env python3

import pickle
import numpy as np
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from os.path import exists
import argparse
import sys
from copy import deepcopy

def main():
    """
    Reads a saved stack file, calculates all possible interferometric pairs,
    filters them based on user-defined thresholds, and visualizes the results.
    """
    parser = argparse.ArgumentParser(
        description='A comprehensive script for InSAR pair selection, filtering, and visualization.',
        formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument('-f', '--file_path', type=str, required=True,
                        help='Path to the stack file (e.g., data/ascending/ascending_122_131.pkl).')
    parser.add_argument('-t', '--temporal_baseline', type=int, default=100,
                        help='Maximum temporal baseline for SBAS pairs in days (default: 100).')
    parser.add_argument('-p', '--perpendicular_baseline', type=int, default=100,
                        help='Maximum perpendicular baseline for SBAS pairs in meters (default: 100).')
    parser.add_argument('-m', '--max_master_baseline', type=int, default=150,
                        help='Maximum master frame\'s baseline for filtering (default: 150).')
    parser.add_argument('-s', '--max_slave_baseline', type=int, default=150,
                        help='Maximum slave frame\'s baseline for filtering (default: 150).')
    
    args = parser.parse_args()

    if not exists(args.file_path):
        print(f"Error: The specified file '{args.file_path}' was not found.")
        sys.exit(1)

    try:
        with open(args.file_path, 'rb') as f:
            stack = pickle.load(f)
    except Exception as e:
        print(f"Error reading stack file: {e}")
        sys.exit(1)

    print(f"Loaded {len(stack)} scenes from '{args.file_path}'.")
    
    # --- Part 1: SBAS Pair Selection and Plotting ---
    print("\n--- Step 1: Calculating and filtering SBAS pairs ---")
    
    inter_pairs = []
    # Use a deep copy to not alter the original stack
    temp_stack = deepcopy(stack)
    
    for i in temp_stack:
        for j in temp_stack:
            if i.properties['fileID'] != j.properties['fileID']:
                t_bl = np.abs(i.properties['temporalBaseline'] - j.properties['temporalBaseline'])
                p_bl = np.abs(i.properties['perpendicularBaseline'] - j.properties['perpendicularBaseline'])
                
                inter_pairs.append([
                    i.properties['fileID'],
                    j.properties['fileID'],
                    t_bl,
                    p_bl,
                    i.properties['temporalBaseline'],
                    i.properties['perpendicularBaseline'],
                    j.properties['temporalBaseline'],
                    j.properties['perpendicularBaseline']
                ])

    sbas_pairs = []
    for pair in inter_pairs:
        if (pair[2] < args.temporal_baseline and 
            pair[3] < args.perpendicular_baseline and 
            np.abs(pair[5]) < args.max_master_baseline and 
            np.abs(pair[7]) < args.max_slave_baseline):
            sbas_pairs.append(pair)

    print(f"Filtered {len(sbas_pairs)} SBAS pairs based on the given criteria.")
    
    # Save the sbas interferometric pairs to a pickle file
    with open('./data/sbas_inter_pairs.pkl', 'wb') as f:
        pickle.dump(sbas_pairs, f)


    #%% Loop over the stack and get the prependical and temporal baselines and 
    # store them in a lists then plot them 
    pp_ls = []
    tm_ls = []
    for i in stack:
       pp_ls.append(i.properties['perpendicularBaseline'])
       tm_ls.append(i.properties['temporalBaseline'])

    plt.figure(figsize=(8,5), dpi=100)
    plt.plot(tm_ls, pp_ls, 'o')
 
    plt.ylabel('Perpendicular Baseline (m)')
    plt.title('Temporal vs. Perpendicular Baselines of the Stack')
    plt.grid(True)
    
    if sbas_pairs:
        plt.figure(figsize=(8, 5), dpi=100)
        
        # Plot connections
        for pair in sbas_pairs:
            plt.plot([pair[4], pair[6]], [pair[5], pair[7]], 'k-', linewidth=0.5)
        
        # Plot points
        tm_ls_sbas = [pair[4] for pair in sbas_pairs]
        pp_ls_sbas = [pair[5] for pair in sbas_pairs]
        plt.plot(tm_ls_sbas, pp_ls_sbas, 'go', alpha=0.75)
        
        plt.xlabel('Temporal Baseline (Days)')
        plt.ylabel('Perpendicular Baseline (m)')
        plt.title('SBAS Pairs: Temporal vs. Perpendicular Baselines')
        plt.grid(True)

    else:
        print("No SBAS pairs were found with the specified filtering criteria. Skipping plot.")
        
    # --- Part 2: PSI Pair Selection and Plotting ---
    print("\n--- Step 2: Finding optimal master and creating PSI pairs ---")
    
    if not stack:
        print("Stack is empty. Cannot find optimal master.")
        sys.exit(0)

    # Calculate total baselines for each scene
    tbl_pbl_lst = []
    for i in stack:
        tbl_val = 0
        pbl_val = 0
        for j in stack:
            if i.properties['fileID'] != j.properties['fileID']:
                t_bl = np.abs(i.properties['temporalBaseline'] - j.properties['temporalBaseline'])
                p_bl = np.abs(i.properties['perpendicularBaseline'] - j.properties['perpendicularBaseline'])
                tbl_val += t_bl
                pbl_val += p_bl
        tbl_pbl_lst.append([tbl_val, pbl_val, i.properties['fileID']])

    # Find the optimal master with the lowest combined baseline
    tbl_pbl_arr = np.array(tbl_pbl_lst, dtype=object)
    min_idx = np.argmin(tbl_pbl_arr[:, 0].astype(float) + tbl_pbl_arr[:, 1].astype(float))
    master_id = tbl_pbl_arr[min_idx, 2]
    
    print('-----------------------------------------------')
    print('Optimal interferometric master is:', master_id)
    print('-----------------------------------------------')

    master_frame = next(item for item in stack if item.properties['fileID'] == master_id)
    m_pbl = master_frame.properties['perpendicularBaseline']
    m_tbl = master_frame.properties['temporalBaseline']

    # Create PSI pairs relative to the optimal master
    psi_pairs = []
    tm_ls_psi = []
    pp_ls_psi = []
    k = 1
    for i in stack:
        if i.properties['fileID'] != master_frame.properties['fileID']:
            slave_id = i.properties['fileID']
            
            t_bl_relative = i.properties['temporalBaseline'] - m_tbl
            p_bl_relative = i.properties['perpendicularBaseline'] - m_pbl

            tm_ls_psi.append(t_bl_relative)
            pp_ls_psi.append(p_bl_relative)

            psi_pairs.append([master_id, slave_id, t_bl_relative, p_bl_relative])
            ####print(f"Master: {master_id}, Slave {k}: {slave_id}")
            k += 1

    print(f'----------- Number of PSI pairs: {len(psi_pairs)}-----------')

    # --- Visualize the PSI Pairs ---
    if psi_pairs:
        plt.figure(figsize=(8, 5), dpi=100)
        
        # Plot connections
        for pair in psi_pairs:
            plt.plot([0, pair[2]], [0, pair[3]], 'k-', linewidth=0.5)

        # Plot points
        plt.plot([0], [0], 'ko', alpha=0.75, label='Master')
        plt.plot(tm_ls_psi, pp_ls_psi, 'go', alpha=0.75, label='Slave')

        plt.grid(True)
        plt.xlabel('Temporal Baseline (Days)')
        plt.ylabel('Perpendicular Baseline (m)')
        plt.title('PSI Pairs: Temporal vs. Perpendicular Baselines')
        plt.legend()
        plt.show()

        # Save the psi interferometric pairs to a pickle file
        with open('./data/psi_inter_pairs.pkl', 'wb') as f:
            pickle.dump(psi_pairs, f)
    
if __name__ == "__main__":
    main()
    
