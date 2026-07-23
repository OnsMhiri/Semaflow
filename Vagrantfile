Vagrant.configure("2") do |config|

  config.vm.box = "ubuntu/jammy64"

  # Use your own SSH key (same as production)
  config.ssh.insert_key = false
  config.ssh.private_key_path = ["~/.vagrant.d/insecure_private_key", "~/.ssh/id_rsa"]

  nodes = {
    "controlplane" => {ram: 3072, cpu: 2, ip: "192.168.50.10", disk: false},
    "wr1"          => {ram: 2048, cpu: 2, ip: "192.168.50.11", disk: true},
    "wr2"          => {ram: 2048, cpu: 2, ip: "192.168.50.12", disk: true}
  }

  nodes.each do |name, opts|
    config.vm.define name do |node|
      node.vm.hostname = name
      node.vm.network "private_network", ip: opts[:ip]

      # Copy your SSH public key to VMs
      node.vm.provision "file", source: "~/.ssh/id_rsa.pub", destination: "~/.ssh/authorized_keys"

      node.vm.provider "virtualbox" do |vb|
        vb.name   = name
        vb.memory = opts[:ram]
        vb.cpus   = opts[:cpu]

        # Attach a 10 GB secondary disk for Longhorn on worker nodes only
        if opts[:disk]
          disk_path = File.join(Dir.pwd, ".vagrant", "#{name}-longhorn.vdi")
          unless File.exist?(disk_path)
            vb.customize ["createmedium", "disk",
                          "--filename", disk_path,
                          "--size",     10240,
                          "--format",   "VDI"]
          end
          vb.customize ["storageattach", :id,
                        "--storagectl", "SCSI",
                        "--port",       2,
                        "--device",     0,
                        "--type",       "hdd",
                        "--medium",     disk_path]
        end
      end
    end
  end

  
end